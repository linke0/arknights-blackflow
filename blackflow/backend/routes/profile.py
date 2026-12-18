"""路由：用户主页、站内通知、拉黑。

拆成独立模块而不是塞进 community：它同时用到帖子、好友、拉黑三块数据，
放在任何一个既有模块里都会造成循环引用。
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from database import get_db
from deps import get_current_user, require_login, has_pro_access
from models import Block, Comment, Friendship, Notification, Post, User
from relations import blocked_by_me, i_blocked, is_blocked_pair
from routes.community import _post_brief, _ts
from timeutil import utcnow

router = APIRouter(prefix="/api", tags=["profile"])


# ---------------------------------------------------------------- 用户主页
@router.get("/users/{user_id}")
def user_profile(user_id: int,
                 viewer: User | None = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    """公开主页：昵称、角色、注册时间、在架帖子数、最近帖子。

    刻意不返回最后登录时间、token_version 这类运维字段 ——
    主页是给别人看的，不是后台。
    """
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "用户不存在"})
    if u.is_active is not None and int(u.is_active) == 0:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "用户不存在"})

    is_me = bool(viewer and viewer.user_id == user_id)
    if viewer is not None and not is_me and is_blocked_pair(db, viewer.user_id, user_id):
        # 互相拉黑的关系里，主页也不该能逛
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "用户不存在"})

    post_q = (db.query(func.count()).select_from(Post)
                .filter(Post.user_id == user_id, Post.deleted_at.is_(None),
                        Post.status == "published"))
    comment_q = (db.query(func.count()).select_from(Comment)
                   .filter(Comment.user_id == user_id, Comment.deleted_at.is_(None),
                           Comment.status == "published"))

    friend = False
    if viewer is not None and not is_me:
        friend = (db.query(Friendship)
                    .filter(Friendship.status == "accepted")
                    .filter(((Friendship.user_id == viewer.user_id) & (Friendship.friend_id == user_id)) |
                            ((Friendship.user_id == user_id) & (Friendship.friend_id == viewer.user_id)))
                    .first()) is not None

    rows = (db.query(Post).filter(Post.user_id == user_id,
                                  Post.deleted_at.is_(None),
                                  Post.status == "published")
              .order_by(Post.post_id.desc()).limit(20).all())

    return {
        "user": {
            "user_id": u.user_id,
            "nickname": u.nickname,
            "role": u.role,
            "pro": has_pro_access(u, db),
            "create_time": _ts(u.create_time),
            "post_count": post_q.scalar() or 0,
            "comment_count": comment_q.scalar() or 0,
        },
        "relation": {
            "is_me": is_me,
            "is_friend": friend,
            "blocked_by_me": bool(viewer and not is_me
                                  and i_blocked(db, viewer.user_id, user_id)),
            "can_message": bool(friend),
        },
        "posts": [_post_brief(p, u, viewer) for p in rows],
    }


# ---------------------------------------------------------------- 通知
@router.get("/notifications")
def list_notifications(limit: int = Query(30, ge=1, le=100),
                       unread_only: bool = False,
                       user: User = Depends(require_login),
                       db: Session = Depends(get_db)):
    q = db.query(Notification).filter(Notification.user_id == user.user_id)
    unread = q.filter(Notification.read_at.is_(None)).count()
    if unread_only:
        q = q.filter(Notification.read_at.is_(None))
    rows = q.order_by(Notification.notification_id.desc()).limit(limit).all()
    return {
        "unread": unread,
        "items": [{
            "notification_id": n.notification_id,
            "type": n.type,
            "ref_id": n.ref_id,
            "text": n.text,
            "read": n.read_at is not None,
            "create_time": _ts(n.create_time),
        } for n in rows],
    }


class ReadIn(BaseModel):
    ids: list[int] | None = None       # 不传 = 全部标为已读


@router.post("/notifications/read")
def mark_read(payload: ReadIn, user: User = Depends(require_login),
              db: Session = Depends(get_db)):
    q = db.query(Notification).filter(Notification.user_id == user.user_id,
                                      Notification.read_at.is_(None))
    if payload.ids:
        q = q.filter(Notification.notification_id.in_(payload.ids[:200]))
    n = q.update({"read_at": utcnow()}, synchronize_session=False)
    db.commit()
    return {"read": int(n or 0)}


# ---------------------------------------------------------------- 拉黑
@router.get("/blocks")
def list_blocks(user: User = Depends(require_login), db: Session = Depends(get_db)):
    ids = list(blocked_by_me(db, user.user_id))
    if not ids:
        return []
    names = {u.user_id: u.nickname for u in db.query(User).filter(User.user_id.in_(ids)).all()}
    return [{"user_id": i, "nickname": names.get(i, "已注销")} for i in ids]


@router.post("/users/{user_id}/block", status_code=201)
def block_user(user_id: int, user: User = Depends(require_login),
               db: Session = Depends(get_db)):
    """拉黑：不再看到对方内容，对方也发不了申请和私聊。不通知对方。"""
    if user_id == user.user_id:
        raise HTTPException(400, detail={"code": "SELF", "message": "不能拉黑自己"})
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "用户不存在"})
    exist = (db.query(Block)
               .filter(Block.user_id == user.user_id, Block.blocked_id == user_id).first())
    if exist is not None:
        return {"blocked": True, "already": True}

    db.add(Block(user_id=user.user_id, blocked_id=user_id))
    # 顺手解除好友关系：拉黑还留着好友位，私聊入口就会出现
    db.query(Friendship).filter(
        ((Friendship.user_id == user.user_id) & (Friendship.friend_id == user_id)) |
        ((Friendship.user_id == user_id) & (Friendship.friend_id == user.user_id))
    ).delete(synchronize_session=False)
    db.commit()
    return {"blocked": True}


@router.delete("/users/{user_id}/block")
def unblock_user(user_id: int, user: User = Depends(require_login),
                 db: Session = Depends(get_db)):
    n = (db.query(Block)
           .filter(Block.user_id == user.user_id, Block.blocked_id == user_id)
           .delete(synchronize_session=False))
    db.commit()
    return {"unblocked": bool(n)}
