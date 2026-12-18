"""拉黑关系查询。

规则（刻意做成单向、静默）：
- A 拉黑 B：A 不再看到 B 的帖子和评论；B 不能加 A 好友、不能给 A 发私聊；
- B 收不到任何「你被拉黑了」的提示 —— 拉黑一旦通知，就变成了一次冲突；
- 判断「能不能互相看到」时取双向：A 拉黑 B 和 B 拉黑 A 效果一样，
  都是「这两人不该再有内容往来」。
"""
from sqlalchemy import or_
from sqlalchemy.orm import Session

from models import Block


def blocked_ids(db: Session, user_id: int) -> set[int]:
    """与该用户存在任一方向拉黑关系的 user_id 集合。"""
    if not user_id:
        return set()
    rows = (db.query(Block)
              .filter(or_(Block.user_id == user_id, Block.blocked_id == user_id)).all())
    out: set[int] = set()
    for r in rows:
        out.add(r.blocked_id if r.user_id == user_id else r.user_id)
    return out


def blocked_by_me(db: Session, user_id: int) -> set[int]:
    rows = db.query(Block).filter(Block.user_id == user_id).all()
    return {r.blocked_id for r in rows}


def is_blocked_pair(db: Session, a: int, b: int) -> bool:
    """两人之间是否存在拉黑（任一方向）。"""
    return (db.query(Block)
              .filter(or_(
                  (Block.user_id == a) & (Block.blocked_id == b),
                  (Block.user_id == b) & (Block.blocked_id == a)))
              .first()) is not None


def i_blocked(db: Session, user_id: int, other_id: int) -> bool:
    return (db.query(Block)
              .filter(Block.user_id == user_id, Block.blocked_id == other_id)
              .first()) is not None
