"""接口限流（进程内滑动窗口）。

自评审 C-13 / B20 修正：登录、注册、识别建任务此前完全无限流，可被暴力破解或刷爆。

实现取舍：
- 进程内 `deque` + `Lock`，足够单实例骨架；**多实例部署必须换 Redis**（见 PRD 9 章）。
- 按「接口名 + 客户端 IP」计数；登录额外按「接口名 + 昵称」计数，防止换 IP 打同一账号。
- 超限返回 429 + `Retry-After`，错误码 `RATE_LIMITED`。
"""
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

# 接口名 → (次数, 窗口秒)
LIMITS = {
    "login": (10, 60),
    "register": (5, 60),
    "recognition": (30, 60),
    # 内容类：按「登录用户」计数，防止一个号脚本刷屏把首页和库撑爆
    "post": (5, 60),          # 发帖：5 条/分钟
    "comment": (15, 60),      # 评论：15 条/分钟
    "message": (30, 60),      # 私聊：30 条/分钟
    "appeal": (3, 3600),      # 申诉：3 次/小时
    "pwd_reset": (3, 3600),   # 忘记密码：3 次/小时/IP（匿名入口，防刷）
    "pwd_reset_confirm": (10, 3600),  # 凭邮件令牌重置密码：10 次/小时/IP
    "email_code": (5, 3600),  # 绑定邮箱验证码：每用户 5 次/小时
    "email_verify": (10, 900),  # 校验邮箱验证码：每用户 10 次/15 分钟（防 6 位码被穷举）
    "report": (10, 3600),     # 举报：10 次/小时（防着一口气报全站）
    "ai_chat": (20, 300),     # AI 客服「米格鲁」：20 条/5 分钟/IP
}

_buckets: dict[str, deque] = defaultdict(deque)
_lock = threading.Lock()


def reset():
    """清空计数（测试用）。"""
    with _lock:
        _buckets.clear()


def _allow(key: str, limit: int, window: int) -> tuple[bool, int]:
    now = time.monotonic()
    with _lock:
        q = _buckets[key]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= limit:
            retry_after = int(window - (now - q[0])) + 1
            return False, max(retry_after, 1)
        q.append(now)
        return True, 0


def enforce(name: str, identity: str):
    limit, window = LIMITS.get(name, (60, 60))
    ok, retry_after = _allow(f"{name}:{identity}", limit, window)
    if not ok:
        raise HTTPException(
            status_code=429,
            detail={"code": "RATE_LIMITED",
                    "message": f"请求过于频繁，请 {retry_after} 秒后重试"},
            headers={"Retry-After": str(retry_after)},
        )


def client_ip(request: Request) -> str:
    """取客户端 IP；反向代理场景应以可信代理配置为准（此处不信任 X-Forwarded-For）。"""
    return request.client.host if request.client else "unknown"


def limit_login_ip(request: Request):
    """登录：按 IP 的滑动窗口。这是唯一一层对「所有人」都生效的限制。"""
    enforce("login", f"ip:{client_ip(request)}")


def limit_login_name(nickname: str, ip: str | None = None):
    """登录：按「IP + 昵称」的滑动窗口。

    为什么 key 里要带 IP：原来只按昵称计数是一个**全站共享的桶**，
    别人拿你的昵称狂发请求，桶一满，你自己从任何地方都登不进来（拒绝服务）。
    带上 IP 后，谁刷谁自己被限，锁不到别人。
    """
    enforce("login", f"name:{ip or 'unknown'}|{nickname.lower()}")


def limit_login(request: Request, nickname: str = ""):
    """兼容旧调用：IP +（可选）昵称。"""
    ip = client_ip(request)
    limit_login_ip(request)
    if nickname:
        limit_login_name(nickname, ip)


def limit_register(request: Request):
    enforce("register", f"ip:{client_ip(request)}")


def limit_recognition(request: Request):
    enforce("recognition", f"ip:{client_ip(request)}")


def limit_user(name: str, user_id: int):
    """按登录用户限流（内容类接口用这个）。

    内容接口已经有登录态，不需要再按 IP —— 按 uid 更准，也不会误伤同一网吧/校园网的人。
    """
    enforce(name, f"uid:{user_id}")
