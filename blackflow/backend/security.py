"""口令哈希与会话令牌（不依赖第三方库）。

自评审 C-01 修正：
- 原实现信任 `X-User-Id` 请求头，任何客户端都能冒充任意用户；
- 注册允许客户端传 role=admin，可自建管理员；
- 登录只按昵称查人，无口令校验。

现在：
1. 口令用 PBKDF2-HMAC-SHA256 + 随机盐（标准库实现，生产建议换 argon2id）；
2. 会话令牌 = base64url(payload) + '.' + HMAC-SHA256 签名，含过期时间；
3. 服务端只认 `Authorization: Bearer <token>`，不再读任何自定义身份头。
"""
import base64
import hashlib
import hmac
import json
import os
import time

from config import SECRET_KEY

PBKDF2_ITERATIONS = 600_000   # OWASP 2023 建议值（SHA-256），旧哈希按记录里的迭代数校验，兼容
TOKEN_TTL_SECONDS = 7 * 24 * 3600   # 7 天：社区类站点，12 小时太短，一天要重登两次


# ---------- 口令 ----------
def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ITERATIONS)
    return "pbkdf2_sha256${}${}${}".format(
        PBKDF2_ITERATIONS,
        base64.b64encode(salt).decode(),
        base64.b64encode(dk).decode(),
    )


# 临时密码字符集：去掉 0/O/1/I/l 这些看手写会认错的字符
TEMP_PWD_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789abcdefghjkmnpqrstuvwxyz"


def gen_temp_password(n: int = 10) -> str:
    """给「管理员重置密码」生成一次性临时密码。

    长度 10、字母数字混排，必然满足注册时的强度规则（≥8 位且含字母和数字），
    用户拿它登录后再自行改掉。
    """
    import secrets as _secrets
    while True:
        pwd = "".join(_secrets.choice(TEMP_PWD_ALPHABET) for _ in range(n))
        if any(c.isdigit() for c in pwd) and any(c.isalpha() for c in pwd):
            return pwd


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iters, salt_b64, hash_b64 = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), base64.b64decode(salt_b64), int(iters))
        return hmac.compare_digest(dk, base64.b64decode(hash_b64))
    except Exception:
        return False


def needs_rehash(stored: str) -> bool:
    """旧哈希的迭代次数低于当前标准时，登录成功后顺手升级。

    好处：不用强制所有人改密码，活跃用户会自然迁移到更强的哈希；
    不活跃的老账号也仍然是 PBKDF2，只是迭代少一点。
    """
    try:
        algo, iters, _salt, _h = stored.split("$")
        return algo == "pbkdf2_sha256" and int(iters) < PBKDF2_ITERATIONS
    except Exception:
        return False


# ---------- 令牌 ----------
def _b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _sign(payload_b64: str) -> str:
    mac = hmac.new(SECRET_KEY.encode(), payload_b64.encode(), hashlib.sha256).digest()
    return _b64e(mac)


def create_token(user_id: int, token_version: int = 0,
                 ttl: int = TOKEN_TTL_SECONDS) -> str:
    """签发令牌。`ver` 与 user.token_version 绑定，登出后旧令牌立即失效。"""
    payload = {"uid": user_id, "ver": token_version, "exp": int(time.time()) + ttl}
    payload_b64 = _b64e(json.dumps(payload, separators=(",", ":")).encode())
    return f"{payload_b64}.{_sign(payload_b64)}"


def decode_token_payload(token: str) -> dict | None:
    """校验签名与过期，返回 payload；失败返回 None。"""
    try:
        payload_b64, sig = token.split(".", 1)
        if not hmac.compare_digest(sig, _sign(payload_b64)):
            return None
        payload = json.loads(_b64d(payload_b64))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        if int(payload.get("uid", 0)) <= 0:
            return None
        return payload
    except Exception:
        return None


def decode_token(token: str) -> int | None:
    """只要用户 id（保留旧接口）。吊销校验在 deps 层做（需要查库）。"""
    payload = decode_token_payload(token)
    return int(payload["uid"]) if payload else None
