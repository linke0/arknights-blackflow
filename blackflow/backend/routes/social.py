"""路由：好友与私聊。

状态机尽量简单：
  申请 pending ──接受──> accepted
              └─拒绝─> rejected（保留记录，避免反复申请骚扰）
  解除好友 => 直接删行，两边同时消失（不做「单方面拉黑」这种半吊子状态）

私聊只允许 accepted 好友之间发，禁言同样生效。实时性用前端轮询，不做 WebSocket。
"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from database import get_db
from deps import require_login
from models import Friendship, Message, User
from timeutil import utcnow
import ratelimit
from validators import require_text
import notify
from relations import is_blocked_pair
from routes.community import assert_not_muted

router = APIRouter(prefix="/api/social", tags=["social"])

# 被拒后多久才能再申请（秒）。太短防不住骚扰，太长显得不近人情。
COOLDOWN_SECONDS = 24 * 3600


def _ts(dt):
    return dt.isoformat() + "Z" if dt else None


def _pair(a: int, b: int):
    """好友关系只存一条（发起方在前），查询时两边都要匹配。"""
    return or_(and_(Friendship.user_id == a, Friendship.friend_id == b),
               and_(Friendship.user_id == b, Friendship.friend_id == a))


def _accepted(db: Session, a: int, b: int) -> Friendship | None:
    return (db.query(Friendship).filter(_pair(a, b),
                                        Friendship.status == "accepted").first())


# ---------------------------------------------------------------- 好友列表
@router.get("/friends")
def list_friends(user: User = Depends(require_login), db: Session = Depends(get_db)):
    rows = db.query(Friendship).filter(
        or_(Friendship.user_id == user.user_id,
            Friendship.friend_id == user.user_id),
        Friendship.status == "accepted",
    ).all()

    out = []
    for f in rows:
        other_id = f.friend_id if f.user_id == user.user_id else f.user_id
        other = db.get(User, other_id)
        if other is None:
            continue
        unread = (db.query(Message)
                    .filter(Message.from_user_id == other_id,
                            Message.to_user_id == user.user_id,
                            Message.read_at.is_(None),
                            Message.deleted_at.is_(None)).count())
        last = (db.query(Message)
                  .filter(or_(and_(Message.from_user_id == user.user_id,
                                   Message.to_user_id == other_id),
                              and_(Message.from_user_id == other_id,
                                   Message.to_user_id == user.user_id)),
                          Message.deleted_at.is_(None))
                  .order_by(Message.message_id.desc()).first())
        out.append({
            "friendship_id": f.friendship_id,
            "user_id": other_id,
            "nickname": other.nickname,
            "role": other.role,
            "unread": unread,
            "last_message": (last.content[:40] if last else ""),
            "last_time": _ts(last.create_time) if last else None,
        })
    out.sort(key=lambda x: (x["last_time"] or ""), reverse=True)
    return out


# ---------------------------------------------------------------- 申请
@router.get("/requests")
def list_requests(user: User = Depends(require_login), db: Session = Depends(get_db)):
    incoming = (db.query(Friendship).filter(Friendship.friend_id == user.user_id,
                                            Friendship.status == "pending").all())
    outgoing = (db.query(Friendship).filter(Friendship.user_id == user.user_id,
                                            Friendship.status == "pending").all())

    def pack(rows, other_field):
        res = []
        for f in rows:
            oid = getattr(f, other_field)
            u = db.get(User, oid)
            if u:
                res.append({"friendship_id": f.friendship_id, "user_id": oid,
                            "nickname": u.nickname, "create_time": _ts(f.create_time)})
        return res

    return {"incoming": pack(incoming, "user_id"), "outgoing": pack(outgoing, "friend_id")}


class FriendReq(BaseModel):
    nickname: str = Field(..., min_length=1, max_length=64)


@router.post("/requests", status_code=201)
def send_request(payload: FriendReq, user: User = Depends(require_login),
                 db: Session = Depends(get_db)):
    # 大小写不敏感：登录已经容忍 ADMIN/admin，找人也该一致，
    # 否则用户输入「Admin」会得到「没有这个用户」。
    nick = payload.nickname.strip()
    target = db.query(User).filter(func.lower(User.nickname) == nick.lower()).first()
    if target is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "没有这个用户"})
    if target.user_id == user.user_id:
        raise HTTPException(400, detail={"code": "SELF", "message": "不能加自己为好友"})
    # 被对方拉黑（或自己拉黑了对方）时，用「找不到这个人」挡掉，
    # 不要返回「你被拉黑了」—— 那等于替拉黑方通知了对方。
    if is_blocked_pair(db, user.user_id, target.user_id):
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "没有这个用户"})

    exist = db.query(Friendship).filter(_pair(user.user_id, target.user_id)).first()
    if exist:
        if exist.status == "accepted":
            raise HTTPException(409, detail={"code": "ALREADY_FRIEND", "message": "已经是好友了"})
        if exist.status == "pending":
            raise HTTPException(409, detail={"code": "PENDING", "message": "已发送过申请，等对方处理"})
        # rejected：允许重新申请，但要冷却 —— 否则被拒绝的人可以
        # 无限点「加好友」，等于一个骚扰按钮。
        if exist.update_time is not None:
            gap = (utcnow() - exist.update_time).total_seconds()
            if gap < COOLDOWN_SECONDS:
                left = int(COOLDOWN_SECONDS - gap) // 60 + 1
                raise HTTPException(429, detail={"code": "COOLDOWN",
                                                "message": f"对方刚拒绝过，{left} 分钟后再试"},
                                    headers={"Retry-After": str(int(COOLDOWN_SECONDS - gap))})
        exist.status = "pending"
        exist.user_id = user.user_id
        exist.friend_id = target.user_id
        exist.update_time = utcnow()
        db.commit()
        return {"friendship_id": exist.friendship_id, "status": "pending", "resend": True}

    f = Friendship(user_id=user.user_id, friend_id=target.user_id, status="pending")
    db.add(f)
    notify.push(db, target.user_id, "friend_request",
                f"{user.nickname} 想加你为好友", user.user_id)
    db.commit()
    db.refresh(f)
    return {"friendship_id": f.friendship_id, "status": "pending"}


@router.post("/requests/{friendship_id}/accept")
def accept_request(friendship_id: int, user: User = Depends(require_login),
                   db: Session = Depends(get_db)):
    f = db.get(Friendship, friendship_id)
    if f is None or f.friend_id != user.user_id or f.status != "pending":
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "申请不存在或已处理"})
    f.status = "accepted"
    f.update_time = utcnow()
    notify.push(db, f.user_id, "friend_accept",
                f"{user.nickname} 通过了你的好友申请", user.user_id)
    db.commit()
    return {"friendship_id": f.friendship_id, "status": "accepted"}


@router.post("/requests/{friendship_id}/reject")
def reject_request(friendship_id: int, user: User = Depends(require_login),
                   db: Session = Depends(get_db)):
    f = db.get(Friendship, friendship_id)
    if f is None or f.friend_id != user.user_id or f.status != "pending":
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "申请不存在或已处理"})
    f.status = "rejected"
    f.update_time = utcnow()
    db.commit()
    return {"friendship_id": f.friendship_id, "status": "rejected"}


@router.delete("/friends/{friendship_id}")
def unfriend(friendship_id: int, user: User = Depends(require_login),
             db: Session = Depends(get_db)):
    f = db.get(Friendship, friendship_id)
    if f is None or user.user_id not in (f.user_id, f.friend_id):
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "好友关系不存在"})
    db.delete(f)
    db.commit()
    return {"deleted": True}


# ---------------------------------------------------------------- 私聊
@router.get("/messages/{friend_id}")
def list_messages(friend_id: int, limit: int = Query(50, ge=1, le=200),
                  before_id: int | None = None,
                  user: User = Depends(require_login), db: Session = Depends(get_db)):
    if not _accepted(db, user.user_id, friend_id):
        raise HTTPException(403, detail={"code": "NOT_FRIEND", "message": "只能和好友私聊"})
    if is_blocked_pair(db, user.user_id, friend_id):
        raise HTTPException(403, detail={"code": "BLOCKED", "message": "暂时无法给对方发消息"})
    q = db.query(Message).filter(or_(
        and_(Message.from_user_id == user.user_id, Message.to_user_id == friend_id),
        and_(Message.from_user_id == friend_id, Message.to_user_id == user.user_id)),
        Message.deleted_at.is_(None))
    if before_id:
        q = q.filter(Message.message_id < before_id)
    rows = q.order_by(Message.message_id.desc()).limit(limit).all()
    rows.reverse()
    return [{"message_id": m.message_id, "content": m.content,
             "from_me": m.from_user_id == user.user_id,
             "read_at": _ts(m.read_at), "create_time": _ts(m.create_time)} for m in rows]


class MessageIn(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)


@router.post("/messages/{friend_id}", status_code=201)
def send_message(friend_id: int, payload: MessageIn,
                 user: User = Depends(require_login), db: Session = Depends(get_db)):
    assert_not_muted(user)
    ratelimit.limit_user("message", user.user_id)
    if not _accepted(db, user.user_id, friend_id):
        raise HTTPException(403, detail={"code": "NOT_FRIEND", "message": "只能和好友私聊"})
    if is_blocked_pair(db, user.user_id, friend_id):
        raise HTTPException(403, detail={"code": "BLOCKED", "message": "暂时无法给对方发消息"})
    m = Message(from_user_id=user.user_id, to_user_id=friend_id,
                content=require_text(payload.content, "消息内容"))
    db.add(m)
    db.commit()
    db.refresh(m)
    return {"message_id": m.message_id, "content": m.content, "create_time": _ts(m.create_time)}


@router.delete("/messages/{message_id}")
def recall_message(message_id: int, user: User = Depends(require_login),
                   db: Session = Depends(get_db)):
    """撤回自己发出的消息。

    只有发送者能撤回，且撤回后双方都看不到 —— 私聊里发错人、
    贴错图是常事，没有撤回只能干看着。
    """
    m = db.get(Message, message_id)
    if m is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "消息不存在"})
    if m.from_user_id != user.user_id:
        raise HTTPException(403, detail={"code": "FORBIDDEN", "message": "只能撤回自己发的消息"})
    if m.deleted_at is not None:
        return {"recalled": True, "message_id": message_id, "already": True}
    m.deleted_at = utcnow()
    db.commit()
    return {"recalled": True, "message_id": message_id}


@router.post("/messages/{friend_id}/read")
def mark_read(friend_id: int, user: User = Depends(require_login),
              db: Session = Depends(get_db)):
    n = (db.query(Message)
           .filter(Message.from_user_id == friend_id,
                   Message.to_user_id == user.user_id,
                   Message.read_at.is_(None))
           .update({"read_at": utcnow()}))
    db.commit()
    return {"marked": n}
