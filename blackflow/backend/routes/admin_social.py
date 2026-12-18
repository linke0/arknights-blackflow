"""路由：社区管理（仅 admin）。

先发后审意味着大部分帖子不需要人工介入，管理员主要是**事后处置**：
隐藏 / 驳回 / 删除帖子与评论、禁言用户。所有动作落 admin_audit_log。

为什么不做「删除即软删」：帖子和评论是独立内容，硬删更符合直觉；
真要留证据，审计日志里有记录（谁在什么时候删了哪条）。
"""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from database import get_db
from deps import require_admin, require_super
from models import AdminAuditLog, Comment, Post, PostReport, User
from backup import snapshot
from trash_cleanup import purge_trashed
from storage import hide_upload, show_upload
import notify
from timeutil import utcnow

router = APIRouter(prefix="/api/admin/social", tags=["admin"])

POST_STATUS = ("published", "hidden", "rejected")


def _ts(dt):
    return dt.isoformat() + "Z" if dt else None


def _audit(db, admin, action, target_id, detail=None):
    db.add(AdminAuditLog(admin_user_id=admin.user_id, action=action,
                         target_table="post", target_id=str(target_id), detail_json=detail))


@router.get("/summary")
def summary(admin=Depends(require_admin), db: Session = Depends(get_db)):
    """口径：帖子数不含回收站；回收站和待处理申诉单独给，方便一眼看到「有没有事要做」。"""
    live = db.query(Post).filter(Post.deleted_at.is_(None))
    total = live.count()
    published = live.filter(Post.status == "published").count()
    hidden = live.filter(Post.status == "hidden").count()
    rejected = live.filter(Post.status == "rejected").count()
    deleted = db.query(func.count(Post.post_id)).filter(Post.deleted_at.isnot(None)).scalar() or 0
    appeals = db.query(func.count(Post.post_id)).filter(Post.appeal_status == "pending").scalar() or 0
    comments = db.query(func.count(Comment.comment_id)) \
                 .filter(Comment.deleted_at.is_(None)).scalar() or 0
    muted = db.query(func.count(User.user_id)).filter(User.muted_until > utcnow()).scalar() or 0
    return {"posts": total, "published": published, "hidden": hidden,
            "rejected": rejected, "deleted": deleted, "appeals": appeals,
            "comments": comments, "muted_users": muted}


@router.get("/posts")
def list_posts(
    status: str = "",
    q: str = "",
    limit: int = Query(30, ge=1, le=200),
    offset: int = Query(0, ge=0),
    admin=Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = db.query(Post, User).join(User, Post.user_id == User.user_id)
    if status == "deleted":
        # 回收站里的帖子单独看，不和正常状态混在一起
        query = query.filter(Post.deleted_at.isnot(None))
    else:
        query = query.filter(Post.deleted_at.is_(None))
        if status in POST_STATUS:
            query = query.filter(Post.status == status)
    if q.strip():
        query = query.filter(or_(Post.content.ilike(f"%{q.strip()}%"),
                                 User.nickname.ilike(f"%{q.strip()}%")))
    total = query.count()
    rows = query.order_by(Post.post_id.desc()).offset(max(0, offset)).limit(limit).all()
    return {"total": total, "items": [{
        "post_id": p.post_id,
        "content": p.content,
        "image_url": ("/media/" + p.image_path) if (p.image_path and p.deleted_at is None) else None,
        "status": p.status,
        "reject_reason": p.reject_reason,
        "comment_count": p.comment_count,
        "author": {"user_id": p.user_id, "nickname": u.nickname},
        "create_time": _ts(p.create_time),
    } for p, u in rows]}


class StatusIn(BaseModel):
    status: str
    reason: str | None = Field(default=None, max_length=255)


@router.post("/posts/{post_id}/status")
def set_status(post_id: int, payload: StatusIn,
               admin=Depends(require_admin), db: Session = Depends(get_db)):
    """published=恢复，hidden=临时隐藏，rejected=驳回（作者可见原因）。"""
    if payload.status not in POST_STATUS:
        raise HTTPException(400, detail={"code": "BAD_STATUS",
                                        "message": f"状态只能是 {'/'.join(POST_STATUS)}"})
    p = db.get(Post, post_id)
    if p is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "帖子不存在"})
    p.status = payload.status
    p.reject_reason = payload.reason if payload.status == "rejected" else None
    _audit(db, admin, f"post_{payload.status}", post_id, payload.reason or "")
    db.commit()
    return {"post_id": post_id, "status": p.status, "reject_reason": p.reject_reason}


@router.delete("/posts/{post_id}")
def delete_post(post_id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    p = db.get(Post, post_id)
    if p is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "帖子不存在"})
    if p.deleted_at is not None:
        return {"deleted": True, "post_id": post_id, "already": True}

    # 管理端的删除同样是「进回收站」，作者和管理员都能撤销。物理删除走 hard 参数。
    now = utcnow()
    n = db.query(Comment).filter(Comment.post_id == post_id,
                                 Comment.deleted_at.is_(None)) \
          .update({"status": "deleted", "deleted_at": now, "deleted_by": admin.user_id})
    p.status = "deleted"
    p.deleted_at = now
    p.deleted_by = admin.user_id
    p.comment_count = 0
    _audit(db, admin, "post_delete", post_id, f"comments={n},to_trash=1")
    # 被管理员删掉的帖子要让人知道，否则作者只会觉得「帖子凭空消失」
    notify.push(db, p.user_id, "post_removed",
                f"你的帖子被管理员删除：{(p.content or '')[:30]}", post_id)
    db.commit()
    hide_upload(p.image_path)     # 帖子下了架，图也不该再被公开访问
    return {"deleted": True, "post_id": post_id, "removed_comments": n, "recoverable": True}


@router.get("/posts/{post_id}/comments")
def list_comments(post_id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    """管理端能看到被隐藏的评论（用户端看不到）。"""
    rows = (db.query(Comment, User).join(User, Comment.user_id == User.user_id)
              .filter(Comment.post_id == post_id)
              .order_by(Comment.comment_id.asc()).all())
    return [{"comment_id": c.comment_id, "content": c.content, "status": c.status,
             "deleted": c.deleted_at is not None,
             "author": {"user_id": c.user_id, "nickname": u.nickname},
             "create_time": _ts(c.create_time)} for c, u in rows]


# ---------------------------------------------------------------- 举报处理
@router.get("/reports")
def list_reports(limit: int = Query(50, ge=1, le=200),
                 admin=Depends(require_admin), db: Session = Depends(get_db)):
    """待处理的举报。同一条帖子被多人举报时，一个帖子只出现一次并带上人数。"""
    rows = (db.query(PostReport, Post, User)
              .join(Post, PostReport.post_id == Post.post_id)
              .join(User, PostReport.user_id == User.user_id)
              .filter(PostReport.status == "new")
              .order_by(PostReport.report_id.desc()).limit(limit).all())
    merged = {}
    for r, p, u in rows:
        item = merged.setdefault(p.post_id, {
            "post_id": p.post_id,
            "content": p.content,
            "image_url": ("/media/" + p.image_path) if p.image_path else None,
            "status": p.status,
            "author": {"user_id": p.user_id, "nickname": db.get(User, p.user_id).nickname
                       if db.get(User, p.user_id) else "已注销"},
            "count": 0,
            "reasons": [],
            "report_ids": [],
        })
        item["count"] += 1
        item["reasons"].append(f"{u.nickname}：{r.reason}")
        item["report_ids"].append(r.report_id)
    return {"total": len(merged), "items": list(merged.values())}


class ReportResolveIn(BaseModel):
    action: str                      # ignore / hide / delete
    note: str | None = Field(default=None, max_length=200)


@router.post("/reports/{post_id}/resolve")
def resolve_reports(post_id: int, payload: ReportResolveIn,
                    admin=Depends(require_admin), db: Session = Depends(get_db)):
    """处理一条帖子的所有待处理举报：忽略 / 隐藏 / 删除。"""
    if payload.action not in ("ignore", "hide", "delete"):
        raise HTTPException(400, detail={"code": "BAD_ACTION", "message": "只能是 ignore/hide/delete"})
    p = db.get(Post, post_id)
    if p is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "帖子不存在"})

    if payload.action == "hide" and p.deleted_at is None:
        p.status = "hidden"
    elif payload.action == "delete" and p.deleted_at is None:
        from timeutil import utcnow as _now
        now = _now()
        db.query(Comment).filter(Comment.post_id == post_id,
                                 Comment.deleted_at.is_(None)) \
          .update({"status": "deleted", "deleted_at": now, "deleted_by": admin.user_id})
        p.status = "deleted"
        p.deleted_at = now
        p.deleted_by = admin.user_id
        p.comment_count = 0
        hide_upload(p.image_path)
        # 与直接删帖一致：告诉作者帖子被管理员删了，别让帖子「凭空消失」
        notify.push(db, p.user_id, "post_removed",
                    f"你的帖子被管理员删除：{(p.content or '')[:30]}", post_id)

    db.query(PostReport).filter(PostReport.post_id == post_id,
                                PostReport.status == "new") \
      .update({"status": "handled"})
    _audit(db, admin, f"report_{payload.action}", post_id, payload.note or "")
    db.commit()
    return {"post_id": post_id, "action": payload.action}


# ---------------------------------------------------------------- 申诉处理
@router.get("/appeals")
def list_appeals(limit: int = Query(50, ge=1, le=200),
                 admin=Depends(require_admin), db: Session = Depends(get_db)):
    """待处理的申诉：帖子被管理员删掉后，作者申请恢复。"""
    rows = (db.query(Post, User).join(User, Post.user_id == User.user_id)
              .filter(Post.appeal_status == "pending")
              .order_by(Post.appeal_time.desc()).limit(limit).all())
    return {"total": len(rows), "items": [{
        "post_id": p.post_id,
        "content": p.content,
        "image_url": ("/media/" + p.image_path) if p.image_path else None,
        "author": {"user_id": u.user_id, "nickname": u.nickname},
        "deleted_at": _ts(p.deleted_at),
        "appeal_reason": p.appeal_reason,
        "appeal_time": _ts(p.appeal_time),
    } for p, u in rows]}


class ResolveIn(BaseModel):
    approve: bool
    note: str | None = Field(default=None, max_length=200)


@router.post("/appeals/{post_id}/resolve")
def resolve_appeal(post_id: int, payload: ResolveIn,
                   admin=Depends(require_admin), db: Session = Depends(get_db)):
    """同意则把帖子放回广场（连带评论），驳回只改状态、帖子仍在回收站。"""
    p = db.get(Post, post_id)
    if p is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "帖子不存在"})
    if (p.appeal_status or "none") != "pending":
        raise HTTPException(400, detail={"code": "NO_APPEAL", "message": "没有待处理的申诉"})

    if payload.approve:
        # 只恢复「随这条帖子一起删掉」的评论。
        # 早先这里恢复全部 deleted_at 非空的评论，会把作者更早单独删掉的
        # 评论一起复活，而且 comment_count 不会跟着改 —— 数据就对不上了。
        post_del_at = p.deleted_at
        p.deleted_at = None
        p.deleted_by = None
        p.status = "published"
        # 申诉通过 = 恢复原状：清空申诉状态，以后再被误删还能重新申诉
        p.appeal_status = None
        p.appeal_reason = None
        p.appeal_time = None
        img_to_show = p.image_path
        q = db.query(Comment).filter(Comment.post_id == post_id,
                                     Comment.deleted_at.isnot(None))
        if post_del_at is not None:
            q = q.filter(Comment.deleted_at >= post_del_at - timedelta(seconds=1),
                         Comment.deleted_at <= post_del_at + timedelta(seconds=1))
        n = q.update({"status": "published", "deleted_at": None, "deleted_by": None},
                     synchronize_session=False)
        left = (db.query(func.count()).select_from(Comment)
                  .filter(Comment.post_id == post_id, Comment.status == "published",
                          Comment.deleted_at.is_(None)).scalar() or 0)
        p.comment_count = left
        detail = f"comment={n},count={left}"
        notify.push(db, p.user_id, "appeal",
                    "你的申诉已通过，帖子已恢复显示", post_id)
    else:
        p.appeal_status = "rejected"
        detail = ""
        notify.push(db, p.user_id, "appeal",
                    "你的申诉被驳回，帖子仍在回收站", post_id)

    _audit(db, admin, "appeal_" + ("approve" if payload.approve else "reject"),
           post_id, ((payload.note or "") + (" " + detail if detail else "")).strip())
    db.commit()
    # 帖子恢复显示，图片也要从 .hidden 改回来（否则正文正常、配图 404）
    if payload.approve and p.image_path:
        show_upload(p.image_path)
    return {"post_id": post_id, "approved": payload.approve, "appeal_status": p.appeal_status}


@router.post("/purge-trashed")
def purge_trashed_api(days: int = Query(30, ge=1, le=3650),
                      admin=Depends(require_super), db: Session = Depends(get_db)):
    """把删除超过 N 天的帖子/评论真正删掉（含图片）。

    软删是给「误删挽回」用的，不是永久仓库；超过了就该清。
    """
    stat = purge_trashed(db, days)
    _audit(db, admin, "purge_trashed", "-",
           f"days={days},posts={stat['posts']},comments={stat['comments']}")
    db.commit()
    return stat


@router.delete("/comments/{comment_id}")
def delete_comment(comment_id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    c = db.get(Comment, comment_id)
    if c is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "评论不存在"})
    if c.deleted_at is not None:
        # 幂等：重复删除不重复扣 comment_count、不重复写审计
        return {"deleted": True, "comment_id": comment_id, "recoverable": True,
                "already": True}
    p = db.get(Post, c.post_id)
    if p is not None and (p.comment_count or 0) > 0:
        p.comment_count -= 1
    c.status = "deleted"
    c.deleted_at = utcnow()
    c.deleted_by = admin.user_id
    _audit(db, admin, "comment_delete", comment_id, f"post={c.post_id},to_trash=1")
    db.commit()
    return {"deleted": True, "comment_id": comment_id, "recoverable": True}


class MuteIn(BaseModel):
    days: int = Field(1, ge=1, le=3650)
    reason: str | None = Field(default=None, max_length=255)


@router.post("/users/{user_id}/mute")
def mute_user(user_id: int, payload: MuteIn,
              admin=Depends(require_admin), db: Session = Depends(get_db)):
    """禁言：设置到期时间。管理员不能被禁言（避免互相锁死）。"""
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "用户不存在"})
    if u.role == "admin":
        raise HTTPException(400, detail={"code": "TARGET_ADMIN", "message": "不能禁言管理员"})
    base = utcnow()
    if u.muted_until and u.muted_until > base:
        base = u.muted_until          # 禁言中再加罚，从原到期时间续
    u.muted_until = base + timedelta(days=payload.days)
    _audit(db, admin, "mute_user", user_id, f"days={payload.days},until={u.muted_until}")
    db.commit()
    return {"user_id": user_id, "nickname": u.nickname,
            "muted_until": _ts(u.muted_until)}


@router.delete("/users/{user_id}/mute")
def unmute_user(user_id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "用户不存在"})
    u.muted_until = None
    _audit(db, admin, "unmute_user", user_id, "")
    db.commit()
    return {"user_id": user_id, "nickname": u.nickname, "muted_until": None}
