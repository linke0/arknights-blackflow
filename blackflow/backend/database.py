"""数据库引擎与 Session 管理。

⚠️ 自评审 R2-2 修正：SQLite **默认不启用外键约束**（`PRAGMA foreign_keys` 默认 OFF），
导致所有 ForeignKey 声明形同虚设——可以插入 snapshot_id=99999 的孤儿节点。
这里为每个新连接显式打开该 PRAGMA，并另开一个测试脚本守护它。
"""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from config import DATABASE_URL

IS_SQLITE = DATABASE_URL.startswith("sqlite")

# SQLite 需要 check_same_thread=False 以支持 FastAPI 多线程/异步访问
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if IS_SQLITE else {},
    echo=False,
)

if IS_SQLITE:
    @event.listens_for(engine, "connect")
    def _enable_sqlite_fk(dbapi_conn, _record):
        """每个连接开启外键强制（SQLite 默认 OFF）。"""
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")      # 提升并发读写（C-12）
        cursor.execute("PRAGMA busy_timeout=5000")     # 写锁等待 5s，减少 database is locked
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """FastAPI 依赖：每个请求一个独立 session，用完关闭"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
