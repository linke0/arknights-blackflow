"""路由：社区（帖子 / 评论）。

设计口径：
1. **先发后审**：发出去立刻 published，管理员事后改 hidden / rejected。
2. **禁言优先于一切**：发帖、评论、私聊统一先过 `assert_not_muted`，
   被禁言的人能看不能写，到期自动恢复（不写定时任务，每次读字段判断）。
3. **图片只存路径**：文件落 uploads/posts/年月/，库里存相对路径，
   搬迁只拷目录，不用改数据。
4. **只有作者和管理员能删**：删除是硬删（帖子连带评论），省得列表里全是墓碑。
"""
import base64
import binascii
import os
import re
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

import config
from database import get_db
from deps import get_current_user, require_login, has_pro_access
from models import Comment, Post, PostReport, User, ImageAsset
from storage import UPLOAD_DIR, remove_upload, hide_upload, show_upload
from timeutil import utcnow
from validators import require_text
import notify
import push
from relations import blocked_ids, is_blocked_pair
from imageexif import strip_exif
from thumbnail import make_thumbnail, thumb_relative, THUMB_DIRNAME
import ratelimit
from backup import snapshot

router = APIRouter(prefix="/api/community", tags=["community"])

POST_DIR = os.path.join(UPLOAD_DIR, "posts")
MAX_IMAGE_BYTES = 2_500_000        # 解码后 ≈ 2.4MB，够一张 1600px 的 JPEG
DATA_URL = re.compile(r"^data:image/(jpeg|png);base64,(.+)$", re.S)


def _ts(dt):
    return dt.isoformat() + "Z" if dt else None


def assert_not_muted(user: User):
    """禁言校验。muted_until 为空或已过期都算正常。"""
    if user.muted_until and user.muted_until > utcnow():
        raise HTTPException(403, detail={
            "code": "MUTED",
            "message": f"你已被禁言，解除时间：{user.muted_until.strftime('%Y-%m-%d %H:%M')}（UTC）",
        })


def _used_upload_bytes(db: Session, user_id: int, exclude_rel: str | None = None) -> int:
    """用户已占用上传体积 = 识别原图（ImageAsset）+ 广场帖子图片（磁盘实际大小）。"""
    total = (db.query(func.coalesce(func.sum(ImageAsset.size_bytes), 0))
               .filter(ImageAsset.user_id == user_id).scalar() or 0)
    rows = (db.query(Post.image_path)
              .filter(Post.user_id == user_id, Post.image_path.isnot(None)).all())
    for (rel,) in rows:
        if not rel or rel == exclude_rel:
            continue
        full = os.path.join(UPLOAD_DIR, rel)
        try:
            if os.path.isfile(full):
                total += os.path.getsize(full)
        except OSError:
            pass
    return int(total)


def save_image(data_url: str, db: Session | None = None, user_id: int | None = None,
               exclude_rel: str | None = None) -> str:
    """把前端传的 data URL 存成文件，返回相对路径。超过大小/配额直接拒绝。"""
    m = DATA_URL.match(data_url or "")
    if not m:
        raise HTTPException(400, detail={"code": "BAD_IMAGE", "message": "图片格式不对，只接受 JPEG/PNG"})
    ext = "jpg" if m.group(1) == "jpeg" else "png"
    try:
        raw = base64.b64decode(m.group(2), validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(400, detail={"code": "BAD_IMAGE", "message": "图片数据损坏"})
    if len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(413, detail={"code": "IMAGE_TOO_LARGE",
                                        "message": f"图片太大（{len(raw)//1024}KB），上限 {MAX_IMAGE_BYTES//1024}KB"})
    # 上传配额（E4）：与识别原图共用同一个用户级上限，发帖图片不再是无限制写入
    if db is not None and user_id is not None:
        quota = config.UPLOAD_QUOTA_MB * 1024 * 1024
        used = _used_upload_bytes(db, user_id, exclude_rel)
        if used + len(raw) > quota:
            raise HTTPException(413, detail={
                "code": "QUOTA_EXCEEDED",
                "message": f"上传空间不足：已用 {used // 1024 // 1024}MB / 上限 {config.UPLOAD_QUOTA_MB}MB"})
    raw = strip_exif(raw)     # 手机截图可能带 GPS/机型，别原样发到公网

    bucket = datetime.utcnow().strftime("%Y%m")
    folder = os.path.join(POST_DIR, bucket)
    os.makedirs(folder, exist_ok=True)
    name = f"{uuid.uuid4().hex}.{ext}"
    with open(os.path.join(folder, name), "wb") as f:
        f.write(raw)

    # 顺手生成缩略图。失败不挡上传 —— 前端会回落到原图。
    thumb = make_thumbnail(raw, ext)
    if thumb is not None:
        tdir = os.path.join(folder, THUMB_DIRNAME)
        os.makedirs(tdir, exist_ok=True)
        with open(os.path.join(tdir, name + ".jpg"), "wb") as f:
            f.write(thumb)

    return f"posts/{bucket}/{name}"     # 供 /media/ 前缀访问


def _post_brief(p: Post, author: User | None, viewer: User | None,
                db: Session | None = None, comment_count: int | None = None) -> dict:
    author_pro = bool(author and db is not None and has_pro_access(author, db))
    return {
        "post_id": p.post_id,
        "content": p.content,
        "image_url": ("/media/" + p.image_path) if p.image_path else None,
        "thumb_url": ("/media/" + thumb_relative(p.image_path)) if p.image_path else None,
        "status": p.status,
        "comment_count": p.comment_count if comment_count is None else comment_count,
        "author": {"user_id": p.user_id,
                   "nickname": author.nickname if author else "已注销",
                   "role": author.role if author else "player",
                   "pro": author_pro},
        "mine": bool(viewer and viewer.user_id == p.user_id),
        "create_time": _ts(p.create_time),
        # 编辑过就带上时间，前端显示「已编辑」—— 内容被人改过，读者有权知道
        "edited": bool(p.update_time and p.create_time
                       and (p.update_time - p.create_time).total_seconds() > 1),
        "update_time": _ts(p.update_time),
    }


# ---------------------------------------------------------------- 列表
@router.get("/posts")
def list_posts(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    author_id: int | None = None,
    viewer: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """只返回 published。作者本人能看到自己 hidden 的帖子（避免「我发了却看不见」）。

    回收站里的（deleted_at 非空）任何情况下都不出现在这里 —— 那是 /trash 的职责。
    """
    q = db.query(Post, User).join(User, Post.user_id == User.user_id) \
          .filter(Post.deleted_at.is_(None))
    # 拉黑是双向屏蔽：我拉黑的人、拉黑我的人，都不出现在我的列表里
    bad: set[int] = set()
    if viewer is not None:
        bad = blocked_ids(db, viewer.user_id)
        if bad:
            q = q.filter(Post.user_id.notin_(bad))
    if author_id:
        q = q.filter(Post.user_id == author_id)
        if not viewer or (viewer.user_id != author_id and viewer.role != "admin"):
            q = q.filter(Post.status == "published")
    else:
        q = q.filter(Post.status == "published")

    total = q.count()
    rows = q.order_by(Post.post_id.desc()).offset(max(0, offset)).limit(limit).all()
    counts = {}
    if bad and rows:
        counts = dict(db.query(Comment.post_id, func.count())
                        .filter(Comment.post_id.in_([p.post_id for p, _ in rows]),
                                Comment.status == "published",
                                Comment.deleted_at.is_(None),
                                Comment.user_id.notin_(bad))
                        .group_by(Comment.post_id).all())
    return {"total": total, "limit": limit, "offset": offset,
            "items": [_post_brief(p, u, viewer, db=db,
                                  comment_count=counts.get(p.post_id, 0) if bad else None)
                      for p, u in rows]}


# ---------------------------------------------------------------- 详情
@router.get("/posts/{post_id}")
def get_post(post_id: int,
             viewer: User | None = Depends(get_current_user),
             db: Session = Depends(get_db)):
    p = db.get(Post, post_id)
    if p is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "帖子不存在"})
    if p.deleted_at is not None:
        # 回收站里的帖子只有作者和管理员能打开（要能确认「删的是哪条」）
        is_owner = viewer and viewer.user_id == p.user_id
        is_admin = viewer and viewer.role == "admin"
        if not (is_owner or is_admin):
            raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "帖子不存在"})
    elif p.status != "published":
        is_owner = viewer and viewer.user_id == p.user_id
        is_admin = viewer and viewer.role == "admin"
        if not (is_owner or is_admin):
            raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "帖子不存在"})
    # 拉黑是双向屏蔽：列表/评论/主页都挡了，详情也不能靠直接改 URL 绕过
    if (viewer is not None and viewer.role != "admin"
            and viewer.user_id != p.user_id
            and is_blocked_pair(db, viewer.user_id, p.user_id)):
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "帖子不存在"})
    author = db.get(User, p.user_id)
    cc = None
    if viewer is not None:
        bad = blocked_ids(db, viewer.user_id)
        if bad:
            cc = (db.query(func.count()).select_from(Comment)
                    .filter(Comment.post_id == post_id, Comment.status == "published",
                            Comment.deleted_at.is_(None),
                            Comment.user_id.notin_(bad)).scalar() or 0)
    return {**_post_brief(p, author, viewer, db=db, comment_count=cc),
            "reject_reason": p.reject_reason,
            "deleted_at": _ts(p.deleted_at),
            "deleted_by_self": p.deleted_by == p.user_id,
            "appeal_status": p.appeal_status or "none"}


# ---------------------------------------------------------------- 发帖
class PostIn(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)
    image: str | None = None       # data:image/jpeg;base64,...


@router.post("/posts", status_code=201)
def create_post(payload: PostIn, user: User = Depends(require_login),
                db: Session = Depends(get_db)):
    assert_not_muted(user)
    ratelimit.limit_user("post", user.user_id)
    content = require_text(payload.content, "帖子内容")
    path = save_image(payload.image, db=db, user_id=user.user_id) if payload.image else None
    p = Post(user_id=user.user_id, content=content,
             image_path=path, status="published")
    db.add(p)
    db.commit()
    db.refresh(p)
    return _post_brief(p, user, user, db=db)


# ---------------------------------------------------------------- 改帖
class PostPatchIn(BaseModel):
    content: str | None = Field(default=None, min_length=1, max_length=2000)
    image: str | None = None       # 传新 data URL = 换图；传空串 = 删图；不传 = 不动


@router.patch("/posts/{post_id}")
def update_post(post_id: int, payload: PostPatchIn,
                user: User = Depends(require_login), db: Session = Depends(get_db)):
    """编辑自己的帖子。

    为什么要有：以前写错一个字只能删了重发，**评论会跟着一起没**。
    只允许改「在架且已发布」的帖子 —— 已被隐藏/驳回的不能编辑，
    否则就成了「先发违规内容被驳回，改一改绕过审核」。
    """
    p = db.get(Post, post_id)
    if p is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "帖子不存在"})
    if p.user_id != user.user_id and user.role != "admin":
        raise HTTPException(403, detail={"code": "FORBIDDEN", "message": "只能编辑自己的帖子"})
    if p.deleted_at is not None:
        raise HTTPException(409, detail={"code": "POST_DELETED", "message": "已删除的帖子不能编辑，先恢复"})
    if p.status != "published":
        raise HTTPException(409, detail={"code": "NOT_PUBLISHED",
                                        "message": "已被隐藏或驳回的帖子不能编辑"})

    if payload.content is not None:
        old = p.content
        p.content = require_text(payload.content, "帖子内容")
        if user.role == "admin" and p.user_id != user.user_id:
            from models import AdminAuditLog
            db.add(AdminAuditLog(admin_user_id=user.user_id, action="post_edit",
                                 target_table="post", target_id=str(post_id),
                                 detail_json=f'{{"via":"community","old_len":{len(old)}}}'))

    if payload.image is not None:
        old = p.image_path
        if payload.image == "":
            p.image_path = None
            remove_upload(old)
        else:
            p.image_path = save_image(payload.image, db=db, user_id=user.user_id,
                                      exclude_rel=old)
            remove_upload(old)

    p.update_time = utcnow()
    db.commit()
    db.refresh(p)
    author = db.get(User, p.user_id)
    return {**_post_brief(p, author, user, db=db), "edited": True}


# ---------------------------------------------------------------- 删帖
@router.delete("/posts/{post_id}")
def delete_post(post_id: int, user: User = Depends(require_login),
                db: Session = Depends(get_db)):
    """删除 = 进回收站（可撤销）。

    不真删：打 deleted_at 标记，同时把该帖下的评论一起标记。
    真正的物理删除在 /posts/{id}/hard，只有作者或管理员能调用。
    """
    p = db.get(Post, post_id)
    if p is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "帖子不存在"})
    if p.user_id != user.user_id and user.role != "admin":
        raise HTTPException(403, detail={"code": "FORBIDDEN", "message": "只能删除自己的帖子"})
    if p.deleted_at is not None:
        return {"deleted": True, "post_id": post_id, "already": True}

    now = utcnow()
    p.status = "deleted"
    # 管理员在这里删别人的帖子，等于绕过管理端删帖 —— 必须留痕，
    # 否则内容管理的审计里查不到「谁把这条删了」。
    if user.role == "admin" and p.user_id != user.user_id:
        from models import AdminAuditLog
        db.add(AdminAuditLog(admin_user_id=user.user_id, action="post_delete",
                             target_table="post", target_id=str(post_id),
                             detail_json=f'{{"via":"community","author":{p.user_id}}}'))
    p.deleted_at = now
    p.deleted_by = user.user_id
    # 评论跟着进回收站，恢复帖子时能一起回来
    n = db.query(Comment).filter(Comment.post_id == post_id,
                                 Comment.deleted_at.is_(None)) \
          .update({"status": "deleted", "deleted_at": now, "deleted_by": user.user_id})
    db.commit()
    # 帖子不显示了，图也别继续公开 —— 只改名，恢复时能原样放回
    hide_upload(p.image_path)
    # 评论已一并进回收站，在架评论数归零；恢复时按实际在架评论重算
    p.comment_count = 0
    db.commit()
    return {"deleted": True, "post_id": post_id, "recoverable": True,
            "with_comments": n, "deleted_at": _ts(now)}


@router.post("/posts/{post_id}/restore")
def restore_post(post_id: int, user: User = Depends(require_login),
                 db: Session = Depends(get_db)):
    """从回收站恢复一个帖子（连同被一并删除的评论）。"""
    p = db.get(Post, post_id)
    if p is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "帖子不存在"})
    is_admin = user.role == "admin"
    if p.user_id != user.user_id and not is_admin:
        raise HTTPException(403, detail={"code": "FORBIDDEN", "message": "只能恢复自己的帖子"})
    if p.deleted_at is None:
        return {"restored": False, "reason": "不在回收站"}
    # 管理员删掉的内容，作者不能自己「恢复」绕过管理决定，必须走申诉
    if p.deleted_by is not None and p.deleted_by != p.user_id and not is_admin:
        raise HTTPException(403, detail={"code": "DELETED_BY_ADMIN",
                                        "message": "这条是管理员删除的，请提交申诉"})

    # 只恢复「跟着这次删帖一起进去」的那批评论：
    # 删帖时给帖子和评论写了同一个时间戳，用它当批次标记。
    # 不加这个条件的话，用户更早单独删掉的评论会跟着复活（真实踩过的坑）。
    batch_ts = p.deleted_at
    n = db.query(Comment).filter(Comment.post_id == post_id,
                                 Comment.deleted_at == batch_ts) \
          .update({"status": "published", "deleted_at": None, "deleted_by": None},
                  synchronize_session=False)

    p.deleted_at = None
    p.deleted_by = None
    # 申诉状态要清空：否则批准过一次之后再被删，作者就再也申诉不了（approved 被排除在 can_appeal 之外）
    p.appeal_status = None
    p.appeal_reason = None
    p.appeal_time = None
    # 原状态可能是 hidden / rejected，恢复时统一回 published，避免恢复出来又看不见
    p.status = "published"
    # 计数按实际在架评论重算：上面的批次恢复可能少恢复几条（用户早先自己删的），
    # 只做 +n / -n 的增量会越算越偏。
    p.comment_count = db.query(func.count()).select_from(Comment).filter(
        Comment.post_id == post_id, Comment.status == "published").scalar() or 0
    db.commit()
    show_upload(p.image_path)
    return {"restored": True, "post_id": post_id, "with_comments": n}


@router.delete("/posts/{post_id}/hard")
def hard_delete_post(post_id: int, user: User = Depends(require_login),
                     db: Session = Depends(get_db)):
    """彻底删除（不可恢复）。只在回收站里对单条操作，且先留一份整库快照兜底。"""
    p = db.get(Post, post_id)
    if p is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "帖子不存在"})
    is_admin = user.role == "admin"
    if p.user_id != user.user_id and not is_admin:
        raise HTTPException(403, detail={"code": "FORBIDDEN", "message": "只能删除自己的帖子"})
    if p.deleted_by is not None and p.deleted_by != p.user_id and not is_admin:
        raise HTTPException(403, detail={"code": "DELETED_BY_ADMIN",
                                        "message": "这条是管理员删除的，不能自行彻底删除"})
    snap = snapshot("before-hard-delete-post")
    img = p.image_path
    db.query(Comment).filter(Comment.post_id == post_id).delete()
    db.delete(p)
    db.commit()
    remove_upload(img)
    return {"deleted": True, "hard": True, "post_id": post_id, "snapshot": snap}


# ---------------------------------------------------------------- 评论
@router.get("/posts/{post_id}/comments")
def list_comments(post_id: int, limit: int = Query(100, ge=1, le=300),
                  viewer: User | None = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    # 帖子本身不可见时，评论也不该被匿名拉走（否则删帖只是「藏了正文」，
    # 评论内容仍然从 /comments 漏出去）。作者和管理员例外。
    p = db.get(Post, post_id)
    if p is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "帖子不存在"})
    visible = (p.deleted_at is None and p.status == "published")
    if not visible:
        is_owner = viewer and viewer.user_id == p.user_id
        is_admin = viewer and viewer.role == "admin"
        if not (is_owner or is_admin):
            raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "帖子不存在"})

    cq = (db.query(Comment, User).join(User, Comment.user_id == User.user_id)
            .filter(Comment.post_id == post_id, Comment.status == "published",
                    Comment.deleted_at.is_(None)))
    if viewer is not None:
        bad = blocked_ids(db, viewer.user_id)
        if bad:
            cq = cq.filter(Comment.user_id.notin_(bad))
    rows = cq.order_by(Comment.comment_id.asc()).limit(limit).all()
    return [{
        "comment_id": c.comment_id,
        "content": c.content,
        "author": {"user_id": c.user_id, "nickname": u.nickname, "role": u.role,
                   "pro": has_pro_access(u, db)},
        "mine": bool(viewer and viewer.user_id == c.user_id),
        "create_time": _ts(c.create_time),
    } for c, u in rows]


class CommentIn(BaseModel):
    content: str = Field(..., min_length=1, max_length=1000)


@router.post("/posts/{post_id}/comments", status_code=201)
def create_comment(post_id: int, payload: CommentIn,
                   user: User = Depends(require_login), db: Session = Depends(get_db)):
    assert_not_muted(user)
    ratelimit.limit_user("comment", user.user_id)
    p = db.get(Post, post_id)
    if p is None or p.status != "published":
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "帖子不存在或不可见"})
    c = Comment(post_id=post_id, user_id=user.user_id,
                content=require_text(payload.content, "评论内容"))
    db.add(c)
    # 通知帖子作者（自己评论自己的帖子不通知）
    notify.push_to_author(db, p.user_id, user, "comment",
                          f"{user.nickname} 评论了你的帖子：{payload.content.strip()[:40]}",
                          post_id)
    # 计数随评论一起提交，避免列表页显示 0 条
    p.comment_count = (p.comment_count or 0) + 1
    db.commit()
    db.refresh(c)
    return {"comment_id": c.comment_id, "content": c.content,
            "author": {"user_id": user.user_id, "nickname": user.nickname, "role": user.role,
                       "pro": has_pro_access(user, db)},
            "create_time": _ts(c.create_time)}


class CommentPatchIn(BaseModel):
    content: str = Field(..., min_length=1, max_length=1000)


@router.patch("/comments/{comment_id}")
def update_comment(comment_id: int, payload: CommentPatchIn,
                   user: User = Depends(require_login), db: Session = Depends(get_db)):
    """编辑自己的评论（打错字不用删了重发）。"""
    c = db.get(Comment, comment_id)
    if c is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "评论不存在"})
    if c.user_id != user.user_id and user.role != "admin":
        raise HTTPException(403, detail={"code": "FORBIDDEN", "message": "只能编辑自己的评论"})
    if c.deleted_at is not None:
        raise HTTPException(409, detail={"code": "COMMENT_DELETED",
                                        "message": "已删除的评论不能编辑，先恢复"})
    old = c.content
    c.content = require_text(payload.content, "评论内容")
    if user.role == "admin" and c.user_id != user.user_id:
        from models import AdminAuditLog
        db.add(AdminAuditLog(admin_user_id=user.user_id, action="comment_edit",
                             target_table="comment", target_id=str(comment_id),
                             detail_json=f'{{"via":"community","post":{c.post_id},"old_len":{len(old)}}}'))
    db.commit()
    return {"comment_id": c.comment_id, "content": c.content, "edited": True}


@router.delete("/comments/{comment_id}")
def delete_comment(comment_id: int, user: User = Depends(require_login),
                   db: Session = Depends(get_db)):
    """删除评论 = 进回收站（可撤销）。"""
    c = db.get(Comment, comment_id)
    if c is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "评论不存在"})
    if c.user_id != user.user_id and user.role != "admin":
        raise HTTPException(403, detail={"code": "FORBIDDEN", "message": "只能删除自己的评论"})
    if c.deleted_at is not None:
        return {"deleted": True, "comment_id": comment_id, "already": True}

    p = db.get(Post, c.post_id)
    if p is not None and (p.comment_count or 0) > 0:
        p.comment_count -= 1
    if user.role == "admin" and c.user_id != user.user_id:
        from models import AdminAuditLog
        db.add(AdminAuditLog(admin_user_id=user.user_id, action="comment_delete",
                             target_table="comment", target_id=str(comment_id),
                             detail_json=f'{{"via":"community","post":{c.post_id}}}'))
    c.status = "deleted"
    c.deleted_at = utcnow()
    c.deleted_by = user.user_id
    db.commit()
    return {"deleted": True, "comment_id": comment_id, "recoverable": True}


@router.post("/comments/{comment_id}/restore")
def restore_comment(comment_id: int, user: User = Depends(require_login),
                    db: Session = Depends(get_db)):
    c = db.get(Comment, comment_id)
    if c is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "评论不存在"})
    if c.user_id != user.user_id and user.role != "admin":
        raise HTTPException(403, detail={"code": "FORBIDDEN", "message": "只能恢复自己的评论"})
    if c.deleted_at is None:
        return {"restored": False, "reason": "不在回收站"}
    # 管理员删掉的评论，作者不能自己恢复 —— 否则「删违规评论」
    # 一点用都没有，作者点一下就回来了。和帖子用同一套规则。
    if c.deleted_by is not None and c.deleted_by != c.user_id and user.role != "admin":
        raise HTTPException(403, detail={"code": "DELETED_BY_ADMIN",
                                        "message": "这条评论是管理员删除的，不能自行恢复"})

    # 帖子还在回收站里的话，单恢复评论没有意义（帖子都看不见）
    p = db.get(Post, c.post_id)
    if p is not None and p.deleted_at is not None:
        raise HTTPException(409, detail={"code": "POST_DELETED",
                                        "message": "所属帖子还在回收站里，先恢复帖子"})

    c.status = "published"
    c.deleted_at = None
    c.deleted_by = None
    if p is not None:
        p.comment_count = (p.comment_count or 0) + 1
    db.commit()
    return {"restored": True, "comment_id": comment_id}


# ---------------------------------------------------------------- 回收站
@router.get("/trash")
def trash(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
          scope: str = Query("mine", pattern="^(mine|all)$"),
          viewer: User = Depends(require_login),
          db: Session = Depends(get_db)):
    """回收站：默认只看自己删的；管理员加 scope=all 看全站。"""
    show_all = (viewer.role == "admin" and scope == "all")

    pq = (db.query(Post, User).join(User, Post.user_id == User.user_id)
            .filter(Post.deleted_at.isnot(None)))
    if not show_all:
        pq = pq.filter(Post.user_id == viewer.user_id)
    p_total = pq.count()
    p_rows = pq.order_by(Post.deleted_at.desc()).offset(max(0, offset)).limit(limit).all()

    cq = (db.query(Comment, User).join(User, Comment.user_id == User.user_id)
            .filter(Comment.deleted_at.isnot(None)))
    if not show_all:
        cq = cq.filter(Comment.user_id == viewer.user_id)
    c_total = cq.count()
    c_rows = cq.order_by(Comment.deleted_at.desc()).offset(max(0, offset)).limit(limit).all()

    # 评论要显示「属于哪个帖子」，而那个帖子可能自己也在回收站里
    titles = {}
    ids = {c.post_id for c, _ in c_rows}
    if ids:
        for pid, content, d_at in (db.query(Post.post_id, Post.content, Post.deleted_at)
                                     .filter(Post.post_id.in_(ids)).all()):
            titles[pid] = {"preview": (content or "")[:40], "deleted": d_at is not None}

    return {
        "admin_view": show_all,
        "posts": {"total": p_total, "items": [{
            **_post_brief(p, u, viewer, db=db),
            "deleted_at": _ts(p.deleted_at),
            "deleted_by_self": p.deleted_by == p.user_id,
            # 被管理员删的才需要申诉；自己删的直接「恢复」就行
            "appeal_status": p.appeal_status or "none",
            "appeal_reason": p.appeal_reason,
            "can_appeal": (p.deleted_by != p.user_id)
                          and (p.appeal_status or "none") != "pending",
        } for p, u in p_rows]},
        "comments": {"total": c_total, "items": [{
            "comment_id": c.comment_id,
            "content": c.content,
            "post_id": c.post_id,
            "post": titles.get(c.post_id, {}),
            "author": {"user_id": c.user_id, "nickname": u.nickname,
                       "pro": has_pro_access(u, db)},
            "mine": c.user_id == viewer.user_id,
            "deleted_at": _ts(c.deleted_at),
            # 与帖子同一套规则：自己删的可恢复；管理员删的只有管理员能恢复
            "deleted_by_self": c.deleted_by == c.user_id,
            "can_restore": (viewer.role == "admin" or c.deleted_by == viewer.user_id),
        } for c, u in c_rows]},
    }


# ---------------------------------------------------------------- 举报
class ReportIn(BaseModel):
    reason: str = Field(..., min_length=2, max_length=300)


@router.post("/posts/{post_id}/report", status_code=201)
def report_post(post_id: int, payload: ReportIn,
                user: User = Depends(require_login),
                db: Session = Depends(get_db)):
    """举报一条帖子。同一人对同一帖只留一条待处理记录，避免刷屏管理员。"""
    ratelimit.limit_user("report", user.user_id)
    p = db.get(Post, post_id)
    if p is None or p.deleted_at is not None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "帖子不存在"})
    if p.user_id == user.user_id:
        raise HTTPException(400, detail={"code": "SELF_REPORT", "message": "不能举报自己的帖子"})

    dup = (db.query(PostReport)
             .filter(PostReport.post_id == post_id,
                     PostReport.user_id == user.user_id,
                     PostReport.status == "new")
             .first())
    if dup:
        return {"reported": True, "already": True}

    reason = require_text(payload.reason, "举报理由", 2)
    db.add(PostReport(post_id=post_id, user_id=user.user_id, reason=reason))
    db.commit()
    push.notify("【黑流领航】帖子被举报",
                f"帖子 #{post_id}：{(p.content or '')[:60]}\n"
                f"举报人：{user.nickname}\n理由：{reason[:160]}")
    return {"reported": True}


# ---------------------------------------------------------------- 申诉
class AppealIn(BaseModel):
    reason: str = Field(..., min_length=2, max_length=500)


@router.post("/posts/{post_id}/appeal")
def appeal_post(post_id: int, payload: AppealIn,
                user: User = Depends(require_login),
                db: Session = Depends(get_db)):
    """帖子被管理员删掉后，作者可以申请恢复。

    自己删的不用申诉（回收站里直接点恢复）；同一条帖只能有一条待处理申诉。
    """
    ratelimit.limit_user("appeal", user.user_id)
    p = db.get(Post, post_id)
    if p is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "帖子不存在"})
    if p.user_id != user.user_id:
        raise HTTPException(403, detail={"code": "FORBIDDEN", "message": "只能为自己的帖子申诉"})
    if p.deleted_at is None:
        raise HTTPException(400, detail={"code": "NOT_DELETED", "message": "帖子没被删除，不需要申诉"})
    if p.deleted_by == user.user_id:
        raise HTTPException(400, detail={"code": "SELF_DELETED",
                                        "message": "这条是你自己删的，在回收站直接点恢复就行"})
    if (p.appeal_status or "none") == "pending":
        return {"appealed": True, "status": "pending", "already": True}

    p.appeal_status = "pending"
    p.appeal_reason = require_text(payload.reason, "申诉理由", 2)
    p.appeal_time = utcnow()
    db.commit()
    push.notify("【黑流领航】帖子申诉待处理",
                f"帖子 #{post_id}\n作者：{user.nickname}\n"
                f"申诉理由：{(p.appeal_reason or '')[:200]}")
    return {"appealed": True, "status": "pending"}


# ---------------------------------------------------------------- 我的帖子
@router.get("/me/posts")
def my_posts(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
             user: User = Depends(require_login), db: Session = Depends(get_db)):
    q = db.query(Post).filter(Post.user_id == user.user_id, Post.deleted_at.is_(None))
    total = q.count()
    rows = q.order_by(Post.post_id.desc()).offset(max(0, offset)).limit(limit).all()
    return {"total": total, "items": [_post_brief(p, user, user, db=db) for p in rows]}
