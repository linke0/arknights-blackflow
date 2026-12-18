"""配置层：数据库、密钥、CORS、识别服务。

v3.4 安全修正（自评审 E1/E2）：
- **不再有硬编码弱密钥**。生产必须显式注入 `BLACKFLOW_SECRET_KEY`（≥32 字符）；
  本地/测试则生成随机密钥并持久化到文件（0600），避免「忘了设环境变量 = 令牌可伪造」。
- **CORS 不再用 `*`**。默认只允许本地前端；生产必须显式配置来源白名单。
"""
import os
import secrets

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _load_dotenv(path: str) -> None:
    """加载 backend/.env（可选，KEY=VALUE 每行一个）。

    只补「还没设置的环境变量」：显式注入的环境变量永远优先，
    所以测试/容器/命令行临时覆盖都不会被这个文件干扰。
    文件不存在就跳过；格式写错的行也跳过，不让启动失败。
    """
    try:
        with open(path, encoding="utf-8-sig") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k and k not in os.environ:
                    os.environ[k] = v
    except FileNotFoundError:
        pass


_load_dotenv(os.path.join(BASE_DIR, ".env"))

# 运行环境：dev / test / production
ENV = os.getenv("BLACKFLOW_ENV", "dev").strip().lower()

DATABASE_URL = os.getenv("BLACKFLOW_DB_URL", f"sqlite:///{os.path.join(BASE_DIR, 'blackflow.db')}")

RECOGNITION_SERVICE_URL = os.getenv("BLACKFLOW_RECOGNITION_URL", "http://127.0.0.1:8001")

# 对外站点地址（拼重置密码/验证邮件里的链接）。为空时按请求的 base_url 推断。
PUBLIC_BASE_URL = os.getenv("BLACKFLOW_PUBLIC_BASE_URL", "").rstrip("/")

# AI 客服「米格鲁」：DeepSeek（OpenAI 兼容接口）。Key 为空 = 未接入，聊天接口返回 503。
DEEPSEEK_API_KEY = os.getenv("BLACKFLOW_DEEPSEEK_API_KEY", "").strip()
DEEPSEEK_MODEL = os.getenv("BLACKFLOW_DEEPSEEK_MODEL", "deepseek-flash").strip() or "deepseek-flash"
DEEPSEEK_BASE_URL = os.getenv("BLACKFLOW_DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")

# 上传配额与保留期（E4）
UPLOAD_QUOTA_MB = int(os.getenv("BLACKFLOW_UPLOAD_QUOTA_MB", "200"))
UPLOAD_RETENTION_DAYS = int(os.getenv("BLACKFLOW_UPLOAD_RETENTION_DAYS", "30"))

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100

MIN_SECRET_LEN = 32
_SECRET_FILE = os.path.join(BASE_DIR, ".blackflow_secret")


def _load_secret_key(env: str | None = None, key_path: str | None = None) -> str:
    """取令牌签名密钥。

    优先级：环境变量 > 本地密钥文件 > 生成新文件。
    生产环境**不允许**自动生成（否则每个实例密钥不同，令牌互相失效）。
    """
    env = (env or ENV).lower()
    key_path = key_path or _SECRET_FILE

    raw = os.getenv("BLACKFLOW_SECRET_KEY", "").strip()
    if raw:
        if len(raw) < MIN_SECRET_LEN:
            raise RuntimeError(
                f"BLACKFLOW_SECRET_KEY 至少 {MIN_SECRET_LEN} 字符（当前 {len(raw)}）")
        return raw

    if env == "production":
        raise RuntimeError(
            "生产环境必须显式设置 BLACKFLOW_SECRET_KEY（≥32 字符），禁止自动生成")

    if os.path.exists(key_path):
        with open(key_path, encoding="utf-8") as f:
            stored = f.read().strip()
        if len(stored) >= MIN_SECRET_LEN:
            return stored

    key = secrets.token_urlsafe(48)
    try:
        fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(key)
        print(f"[config] 已生成本地开发密钥：{key_path}（生产请改用环境变量）")
    except OSError as e:  # 只读目录等：退化为进程内随机密钥，重启令牌失效
        print(f"[config] 无法写入密钥文件（{e}），本次使用进程内随机密钥")
    return key


SECRET_KEY = _load_secret_key()


def _load_cors_origins(env: str | None = None) -> list[str]:
    """CORS 来源白名单。禁止 `*`（与 allow_credentials 同用会被浏览器拒绝，且不安全）。"""
    env = (env or ENV).lower()
    raw = os.getenv("BLACKFLOW_CORS_ORIGINS", "").strip()
    if raw:
        origins = [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]
        if "*" in origins:
            raise RuntimeError("BLACKFLOW_CORS_ORIGINS 不允许使用 *（请列具体来源）")
        return origins
    if env == "production":
        raise RuntimeError("生产环境必须设置 BLACKFLOW_CORS_ORIGINS（逗号分隔的具体来源）")
    # 5173 = Vite 开发页；app://blackstream = 桌面端（Electron 自定义协议）连本机后端
    return ["http://127.0.0.1:5173", "http://localhost:5173", "app://blackstream"]


CORS_ORIGINS = _load_cors_origins()
