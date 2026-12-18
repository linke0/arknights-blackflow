"""回收站清理：把「删了很久」的帖子和评论真正删掉。

## 为什么需要

软删除（deleted_at）让误删可以恢复，但删掉的东西会永远留在库里：
表越来越大、备份越来越慢、用户也早就忘了那条帖子。

这里按天龄做物理清理，图片文件一并删掉。

## 什么时候跑

1. 应用启动时跑一次（容器重启就会触发，够用了）；
2. 管理端内容页可以手动点「清理已删除」，立即执行。

不做「每分钟定时」：清理是低频操作，跑太勤只是白白扫表。
"""
from datetime import timedelta

from sqlalchemy import func

from models import AdminAuditLog, Comment, Post
from storage import remove_upload
from timeutil import utcnow

# 默认保留天数：删了 30 天还想找回的，基本不存在了
DEFAULT_KEEP_DAYS = 30


def purge_trashed(db, days: int = DEFAULT_KEEP_DAYS) -> dict:
    """物理删除 deleted_at 早于 days 天的帖子和评论。返回清理条数。

    帖子被清掉时，它下面的评论不管删没删都跟着走（帖子都没了，评论没法展示）。
    """
    cutoff = utcnow() - timedelta(days=days)

    posts = (db.query(Post)
               .filter(Post.deleted_at.isnot(None), Post.deleted_at < cutoff)
               .all())
    imgs: list[str] = []
    comments_with_posts = 0
    for p in posts:
        comments_with_posts += (db.query(func.count())
                                  .select_from(Comment)
                                  .filter(Comment.post_id == p.post_id)
                                  .scalar() or 0)
        imgs.append(p.image_path)
        db.query(Comment).filter(Comment.post_id == p.post_id).delete()
        db.delete(p)

    # 所属帖子还在、但评论自己过期了的情况
    lone_comments = (db.query(Comment)
                       .filter(Comment.deleted_at.isnot(None), Comment.deleted_at < cutoff)
                       .delete(synchronize_session=False))

    db.commit()
    for path in imgs:
        remove_upload(path)

    return {
        "days": days,
        "posts": len(posts),
        "comments": comments_with_posts + int(lone_comments or 0),
        "files": len([i for i in imgs if i]),
    }


def purge_old_audit(db, days: int = 365) -> int:
    """清掉一年前的管理审计。

    审计是给「最近谁动过什么」查的，留一年足够；不清理的话它只增不减。
    """
    cutoff = utcnow() - timedelta(days=days)
    n = (db.query(AdminAuditLog)
           .filter(AdminAuditLog.create_time < cutoff)
           .delete(synchronize_session=False))
    db.commit()
    return int(n or 0)
