"""存储维护（E4）：清理过期原图。

Q-12 原图保留期未定稿，所以做成**可配置 + 默认 dry-run** 的运维脚本，
不在请求路径里自动删数据。
"""
import datetime
import os

from sqlalchemy.orm import Session

from config import BASE_DIR
from models import ImageAsset
from timeutil import utcnow

# 上传目录。默认跟代码放一起（本机跑最省事），容器里则必须指到挂载卷，
# 否则重建容器时原图全丢 —— 用 BLACKFLOW_UPLOAD_DIR=/data/uploads 覆盖。
UPLOAD_DIR = os.getenv("BLACKFLOW_UPLOAD_DIR", os.path.join(BASE_DIR, "uploads"))


def _thumb_variants(rel_path: str) -> list[str]:
    """给定原图相对路径，返回「原图 + 缩略图 + 各自的 .hidden」四条候选路径。

    缩略图存在 posts/202611/_thumbs/xxx.jpg，名字 = 原图名 + .jpg。
    删除/隐藏原图时要把缩略图一起处理，否则列表缩略图会变成 404 死链。
    """
    base = os.path.abspath(UPLOAD_DIR)
    full = os.path.abspath(os.path.join(base, rel_path))
    if not (full == base or full.startswith(base + os.sep)):
        return []
    folder, name = os.path.split(full)
    thumb = os.path.join(folder, "_thumbs", name + ".jpg")
    return [full, full + ".hidden", thumb, thumb + ".hidden"]


def remove_upload(rel_path: str | None) -> bool:
    """删掉上传目录下的一个文件（rel_path 形如 posts/202611/xxx.jpg）。

    路径做前缀校验，避免脏数据里的 ../ 把别的文件带走。
    返回是否真的删了文件；失败不抛异常 —— 清理图片不该让业务操作失败。
    """
    if not rel_path:
        return False
    try:
        done = False
        for path in _thumb_variants(rel_path):
            if os.path.isfile(path):
                os.remove(path)
                done = True
        return done
    except OSError:
        pass
    return False


def _abs(rel_path: str) -> str | None:
    """把相对路径解析到上传目录内；越界返回 None。"""
    if not rel_path:
        return None
    base = os.path.abspath(UPLOAD_DIR)
    full = os.path.abspath(os.path.join(base, rel_path))
    if not (full == base or full.startswith(base + os.sep)):
        return None
    return full


def hide_upload(rel_path: str | None) -> bool:
    """把图片临时「藏起来」：重命名成 xxx.hidden。

    帖子软删时调用 —— 帖子不显示了，图片也不该再被公开 URL 访问到。
    只是改名，恢复时还能原样改回来。
    """
    full = _abs(rel_path or "")
    if not full or not os.path.isfile(full):
        return False
    try:
        os.replace(full, full + ".hidden")
        return True
    except OSError:
        return False


def show_upload(rel_path: str | None) -> bool:
    """和 hide_upload 配对：把 .hidden 改回原名。"""
    full = _abs(rel_path or "")
    if not full:
        return False
    hidden = full + ".hidden"
    if not os.path.isfile(hidden):
        return False
    try:
        os.replace(hidden, full)
        return True
    except OSError:
        return False


def purge_old_uploads(db: Session, days: int, dry_run: bool = True) -> dict:
    """删除超过 days 天的原图记录与文件。返回统计，便于运维核对。"""
    cutoff = utcnow() - datetime.timedelta(days=days)
    rows = db.query(ImageAsset).filter(ImageAsset.create_time < cutoff).all()
    deleted_files, missing = 0, 0
    for r in rows:
        path = os.path.join(UPLOAD_DIR, r.storage_path or "")
        if r.storage_path and os.path.exists(path):
            if not dry_run:
                try:
                    os.remove(path)
                    deleted_files += 1
                except OSError:
                    missing += 1
        if not dry_run:
            db.delete(r)
    if not dry_run:
        db.commit()
    return {
        "dry_run": dry_run,
        "candidates": len(rows),
        "deleted_rows": 0 if dry_run else len(rows),
        "deleted_files": deleted_files,
        "failed_files": missing,
        "cutoff": cutoff.isoformat(),
    }
