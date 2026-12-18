"""删除前的自动快照 —— 给「不可逆操作」留一条后路。

## 为什么需要

用户、帖子、评论、私聊这些删除都是**硬删除**（DELETE 掉就没了），
SQLite 也没有回收站。管理端一次误操作，数据就永久消失。

这里在每次破坏性操作**之前**，用 SQLite 的 `VACUUM INTO` 把整个库复制一份
到 `<数据库目录>/backups/`，文件名带上原因和时间：

    before-delete-user-20261124-195512.db
    before-delete-post-20261124-200104.db

## 为什么用 VACUUM INTO 而不是 cp

库跑在 WAL 模式，`cp` 一个正在写的 .db 会拿到「半截」文件（WAL 里的新数据没进去）。
`VACUUM INTO` 是 SQLite 官方的事务级一致快照：加短暂读锁、生成一个完整的单文件库，
不需要停服务。360KB 的库耗时在毫秒级。

## 失败策略

备份失败**不能**阻塞业务：记日志、返回 None，删除照常执行。
宁可少一份快照，也不能因为磁盘满导致整个管理端不可用。
"""
import logging
import os
import time

from config import DATABASE_URL
from database import engine

log = logging.getLogger("blackflow.backup")

# 最多保留多少份快照（每份约 360KB，40 份 ≈ 14MB，够用且不占空间）
MAX_KEEP = 40
# 超过这个天数的快照优先清理（即使没到 40 份）
KEEP_DAYS = 30

# 容器时区是 UTC，而使用者在北京时间。文件名和列表统一按 UTC+8 显示：
# 否则宿主机 cron 建的 daily-195946 和容器建的 manual-115954 会并排出现，
# 看起来像时间错乱。db 里存的时间不受影响（仍存 UTC，前端转本地）。
TZ_OFFSET = 8 * 3600


def _fmt(ts=None, pattern="%Y%m%d-%H%M%S"):
    return time.strftime(pattern, time.gmtime((time.time() if ts is None else ts) + TZ_OFFSET))


def _sqlite_file():
    """从 DATABASE_URL 取 sqlite 文件的绝对路径；非 sqlite 返回 None。"""
    if not DATABASE_URL.startswith("sqlite"):
        return None
    p = DATABASE_URL[len("sqlite:///"):]
    if p.startswith("/"):          # sqlite:////abs/path → p = "/abs/path"
        return p
    base = os.path.dirname(os.path.abspath(__file__))
    return os.path.abspath(os.path.join(base, p))


DB_FILE = _sqlite_file()
BACKUP_DIR = os.path.join(os.path.dirname(DB_FILE), "backups") if DB_FILE else None


def _ensure_dir():
    if not BACKUP_DIR:
        return
    if not os.path.isdir(BACKUP_DIR):
        os.makedirs(BACKUP_DIR, exist_ok=True)
    # 早先为了让容器能写，这里把目录 chmod 成 777，结果每次快照都会把
    # 备份目录重新放开给全机 —— 备份里有全部密码哈希，等于自己拆墙。
    # 现在容器以 root 运行（实测可写 700 目录），收紧到 700：
    # 只有属主（部署账号）和 root 能进去。
    try:
        os.chmod(BACKUP_DIR, 0o700)
    except Exception:
        pass


def snapshot(reason: str) -> str | None:
    """做一次热备份，返回文件名；失败返回 None（不抛异常）。

    reason 只用小写字母和短横线，它会进文件名，别塞中文或空格。
    """
    if not DB_FILE or not os.path.exists(DB_FILE):
        return None
    try:
        _ensure_dir()
        stamp = _fmt()
        name = f"{reason}-{stamp}.db"
        dest = os.path.join(BACKUP_DIR, name)
        # 同一秒内同 reason 重复触发（比如一次批量删除循环里调了多次），
        # 生成的快照内容完全一样 —— 直接复用第一份，不额外堆文件。
        # 早先这里是加 -2/-3 后缀另存一份，同一次操作会留下一堆内容重复的库。
        if os.path.exists(dest):
            return os.path.basename(dest)

        # VACUUM INTO 不接受绑定参数，路径由本模块生成（无单引号）
        safe = dest.replace("'", "''")
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            conn.exec_driver_sql(f"VACUUM INTO '{safe}'")

        # 快照里有全库内容，包括所有账号的密码哈希。
        # VACUUM INTO 建出来的文件默认 644、group 是容器的 gid（root），
        # 目录虽然是 700，但文件自身也不该给同组读 —— 多一道锁。
        try:
            os.chmod(dest, 0o600)
        except OSError:
            pass

        log.info("已创建快照 %s", name)
        _prune()
        return name
    except Exception:
        log.exception("创建快照失败（不影响本次操作）")
        return None


def _prune():
    """清理旧快照：先按天数，再按数量。任何一步失败都忽略。"""
    try:
        files = []
        for f in os.listdir(BACKUP_DIR):
            if not f.endswith(".db"):
                continue
            p = os.path.join(BACKUP_DIR, f)
            files.append((os.path.getmtime(p), p))
        files.sort(reverse=True)          # 新的在前

        cutoff = time.time() - KEEP_DAYS * 86400
        for i, (mtime, path) in enumerate(files):
            if i >= MAX_KEEP or mtime < cutoff:
                os.remove(path)
    except Exception:
        log.exception("清理旧快照失败")


def list_backups(limit: int = 20):
    """列出最近的快照，供管理端展示。"""
    if not BACKUP_DIR or not os.path.isdir(BACKUP_DIR):
        return []
    rows = []
    for f in os.listdir(BACKUP_DIR):
        if not f.endswith(".db"):
            continue
        p = os.path.join(BACKUP_DIR, f)
        st = os.stat(p)
        # 文件名前缀就是原因，取第一段
        rows.append({
            "name": f,
            "reason": f.split("-2")[0] if "-2" in f else f.replace(".db", ""),
            "size": st.st_size,
            "time": _fmt(st.st_mtime, "%Y-%m-%d %H:%M:%S"),
            "_mtime": st.st_mtime,
        })
    rows.sort(key=lambda x: x["_mtime"], reverse=True)
    for r in rows:
        r.pop("_mtime", None)
    return rows[:limit]
