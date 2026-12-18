"""pytest 夹具：每个测试独立临时库，不污染开发库（自评审 C-08/C-10）。

必须在导入 app 之前设置 BLACKFLOW_DB_URL —— config.py 在导入时读取环境变量。
"""
import os
import tempfile
import uuid

# ---- 先落环境变量，再导入业务模块 ----
_TMP_DIR = tempfile.mkdtemp(prefix="blackflow_test_")
os.environ["BLACKFLOW_DB_URL"] = f"sqlite:///{os.path.join(_TMP_DIR, 'test.db').replace(os.sep, '/')}"
os.environ["BLACKFLOW_ENV"] = "test"
os.environ["BLACKFLOW_SECRET_KEY"] = "test-only-secret-key-0123456789abcdef"
# 隔离上传目录与发信 outbox，测试不污染真实 uploads / .mail_outbox
os.environ["BLACKFLOW_UPLOAD_DIR"] = os.path.join(_TMP_DIR, "uploads")
os.environ["BLACKFLOW_MAIL_OUTBOX"] = os.path.join(_TMP_DIR, "outbox")
os.environ["BLACKFLOW_MAIL_BACKEND"] = "outbox"
# 第三方推送/AI 在测试里一律留空（config.settings 的 .env 加载只补未设置的变量）
os.environ["BLACKFLOW_SERVERCHAN_KEY"] = ""
os.environ["BLACKFLOW_DEEPSEEK_API_KEY"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402
from database import engine, SessionLocal  # noqa: E402
from models import Base, User  # noqa: E402
from security import hash_password, create_token  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    """每个测试前重建 schema + 清空限流计数，保证互不干扰、可重复执行。"""
    import ratelimit
    ratelimit.reset()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)
    ratelimit.reset()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def db():
    s = SessionLocal()
    try:
        yield s
    finally:
        s.close()


def make_user(db, nickname=None, password="Passw0rd!", role="player") -> User:
    u = User(nickname=nickname or f"u{uuid.uuid4().hex[:8]}",
             password_hash=hash_password(password), role=role)
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def auth_headers(user: User) -> dict:
    return {"Authorization": f"Bearer {create_token(user.user_id, user.token_version)}"}
