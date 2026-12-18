"""账号清理：删号前把这个账号的内容与关系收干净。

## 为什么单独成模块

有两个调用方，规则必须完全一致，否则「管理员删号删得干净、用户自己注销
留一堆孤儿数据」这种不对称迟早出事：

1. 管理端删号（`routes/admin_users.py` 的 delete_user / batch）；
2. 用户自助注销（`routes/auth.py` 的 delete-account）。

## 为什么是物理删而不是软删

`post.user_id` / `comment.user_id` 都是外键。只要记录还在，删 `user` 就会
`FOREIGN KEY constraint failed`。想「软删内容 + 删账号」得把外键置空，
那会让帖子变成无主孤儿，列表和详情都得额外处理一遍。

账号都删了，内容跟着走更干净。兜底是**删号前一定先做整库快照**
（`backup.snapshot`），真要找回还有最后手段。
"""
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from models import (
    Block, Comment, EmailVerification, Friendship, Message, Notification,
    PasswordResetRequest, PasswordResetToken, Post, PostReport, Sponsorship,
)


def purge_trashed_content(db: Session, user_id: int) -> list[str]:
    """物理删掉该用户留在回收站里的帖子（连带其评论），返回图片路径。

    调用方在 **commit 之后** 再删文件：事务回滚了图片却已经没了，
    是最难查的一类脏数据。
    """
    imgs: list[str] = []
    posts = db.query(Post).filter(Post.user_id == user_id,
                                  Post.deleted_at.isnot(None)).all()
    for p in posts:
        imgs.append(p.image_path)
        db.query(Comment).filter(Comment.post_id == p.post_id).delete()
        db.delete(p)
    # 帖子还在、但评论被单独删掉的情况
    db.query(Comment).filter(Comment.user_id == user_id,
                             Comment.deleted_at.isnot(None)).delete()
    return imgs


def settle_account(db: Session, user_id: int) -> list[str]:
    """清掉该账号的全部社区痕迹，返回待删的图片路径。

    覆盖：自己发的帖（连带该帖下所有评论）、自己在别处的评论、
    好友关系、私聊、自己发出的举报、赞助记录、站内通知、拉黑关系。
    """
    imgs: list[str] = []
    affected: set[int] = set()

    posts = db.query(Post).filter(Post.user_id == user_id).all()
    for p in posts:
        if p.image_path:
            imgs.append(p.image_path)
        # 帖子下别人的评论也要删：post_id 是外键，留着同样会挡住
        db.query(Comment).filter(Comment.post_id == p.post_id) \
          .delete(synchronize_session=False)
        db.delete(p)

    # 自己在别人帖子下的评论：记下帖子 id，稍后重算计数
    mine = db.query(Comment).filter(Comment.user_id == user_id).all()
    for c in mine:
        affected.add(c.post_id)
        db.delete(c)

    for pid in affected:
        left = (db.query(func.count()).select_from(Comment)
                  .filter(Comment.post_id == pid, Comment.status == "published",
                          Comment.deleted_at.is_(None)).scalar() or 0)
        row = db.get(Post, pid)
        if row is not None:
            row.comment_count = left

    db.query(Friendship).filter(or_(Friendship.user_id == user_id,
                                    Friendship.friend_id == user_id)) \
      .delete(synchronize_session=False)
    db.query(Message).filter(or_(Message.from_user_id == user_id,
                                 Message.to_user_id == user_id)) \
      .delete(synchronize_session=False)
    db.query(PostReport).filter(PostReport.user_id == user_id) \
      .delete(synchronize_session=False)
    db.query(Sponsorship).filter(Sponsorship.user_id == user_id) \
      .delete(synchronize_session=False)
    db.query(Notification).filter(Notification.user_id == user_id) \
      .delete(synchronize_session=False)
    db.query(Block).filter(or_(Block.user_id == user_id,
                               Block.blocked_id == user_id)) \
      .delete(synchronize_session=False)
    # 账号安全相关：邮箱验证码/重置令牌/找回申请都带 user 外键，不删会挡住删号
    db.query(EmailVerification).filter(EmailVerification.user_id == user_id) \
      .delete(synchronize_session=False)
    db.query(PasswordResetToken).filter(PasswordResetToken.user_id == user_id) \
      .delete(synchronize_session=False)
    db.query(PasswordResetRequest).filter(
        or_(PasswordResetRequest.user_id == user_id,
            PasswordResetRequest.handled_by == user_id)) \
      .delete(synchronize_session=False)
    return imgs
