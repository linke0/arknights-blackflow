"""站内通知的落库入口。

只做一件事：往 `notification` 表插一条。调用方负责 commit。

## 为什么文案要存快照

通知是「那一刻发生了什么」的记录。帖子后来被删、用户改了昵称，
历史通知不应该跟着变形，也不该因为关联对象消失而 500。
所以 text 存的是当时的成品句子，ref_id 只用于点击跳转。
"""
from sqlalchemy.orm import Session

from models import Notification, User

MAX_TEXT = 200


def push(db: Session, user_id: int, type_: str, text: str,
         ref_id: int | None = None) -> Notification | None:
    """给 user_id 发一条通知。自己触发自己的动作不通知。"""
    if not user_id:
        return None
    row = Notification(user_id=user_id, type=type_,
                       ref_id=ref_id, text=(text or "")[:MAX_TEXT])
    db.add(row)
    return row


def push_to_author(db: Session, author_id: int, actor: User | None,
                   type_: str, text: str, ref_id: int | None = None):
    """给「内容作者」发通知；作者就是操作者本人时跳过。"""
    if actor is not None and actor.user_id == author_id:
        return None
    return push(db, author_id, type_, text, ref_id)
