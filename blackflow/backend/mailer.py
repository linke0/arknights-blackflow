"""发信适配器：邮箱验证码 / 密码重置链接。

三种后端，按环境变量自动选择（也可用 BLACKFLOW_MAIL_BACKEND 强制指定）：

- `smtp`   任意 SMTP（QQ 邮箱授权码 / 163 / 企业邮）：标准库 smtplib，零依赖
- `resend` Resend HTTP API（免费额度）：只用 urllib，零依赖
- `outbox` 仅开发/测试：写到本地目录 `.mail_outbox/`，不真发
- `none`   生产环境未配置任何发信方式（调用方回落到管理员人工处理）

失败不抛异常：返回 (False, 原因)，业务侧按失败降级处理。
"""
import os
import smtplib
import ssl
import time
import urllib.error
import urllib.request
from email.message import EmailMessage
from email.utils import formataddr

from config import BASE_DIR, ENV

OUTBOX_DIR = os.getenv("BLACKFLOW_MAIL_OUTBOX") or os.path.join(BASE_DIR, ".mail_outbox")


def backend() -> str:
    mode = os.getenv("BLACKFLOW_MAIL_BACKEND", "").strip().lower()
    if mode in ("smtp", "resend", "outbox", "none"):
        return mode
    if os.getenv("BLACKFLOW_SMTP_HOST") and os.getenv("BLACKFLOW_SMTP_USER"):
        return "smtp"
    if os.getenv("BLACKFLOW_RESEND_API_KEY"):
        return "resend"
    if ENV != "production":
        return "outbox"
    return "none"


def from_address() -> str:
    return (os.getenv("BLACKFLOW_MAIL_FROM")
            or os.getenv("BLACKFLOW_SMTP_FROM")
            or os.getenv("BLACKFLOW_SMTP_USER")
            or "no-reply@localhost")


def _send_outbox(to: str, subject: str, text: str) -> tuple[bool, str]:
    try:
        os.makedirs(OUTBOX_DIR, exist_ok=True)
        name = f"{int(time.time() * 1000)}-{os.urandom(3).hex()}.eml"
        path = os.path.join(OUTBOX_DIR, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"To: {to}\nFrom: {from_address()}\nSubject: {subject}\n\n{text}\n")
        print(f"[mail:outbox] {to} | {subject} -> {path}")
        return True, "outbox"
    except OSError as e:
        return False, f"outbox write failed: {e}"


def _send_smtp(to: str, subject: str, text: str) -> tuple[bool, str]:
    host = os.getenv("BLACKFLOW_SMTP_HOST", "").strip()
    port = int(os.getenv("BLACKFLOW_SMTP_PORT", "465") or 465)
    user = os.getenv("BLACKFLOW_SMTP_USER", "").strip()
    password = os.getenv("BLACKFLOW_SMTP_PASSWORD", "")
    if not host or not user:
        return False, "SMTP 配置不完整（BLACKFLOW_SMTP_HOST / USER）"
    security = os.getenv("BLACKFLOW_SMTP_SECURITY", "").strip().lower()
    if security not in ("ssl", "starttls", "none"):
        security = "ssl" if port == 465 else "starttls"

    msg = EmailMessage()
    msg["From"] = formataddr(("黑流领航", from_address()))
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)

    try:
        if security == "ssl":
            with smtplib.SMTP_SSL(host, port, timeout=12, context=ssl.create_default_context()) as s:
                s.login(user, password)
                s.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=12) as s:
                if security == "starttls":
                    s.starttls(context=ssl.create_default_context())
                s.login(user, password)
                s.send_message(msg)
        return True, "smtp"
    except Exception as e:  # noqa: BLE001 — 发信失败要降级，不中断业务
        return False, f"smtp error: {type(e).__name__}: {e}"


def _send_resend(to: str, subject: str, text: str) -> tuple[bool, str]:
    import json
    key = os.getenv("BLACKFLOW_RESEND_API_KEY", "").strip()
    if not key:
        return False, "缺少 BLACKFLOW_RESEND_API_KEY"
    body = json.dumps({
        "from": from_address(), "to": [to], "subject": subject, "text": text,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.resend.com/emails", data=body, method="POST",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                 "User-Agent": "BlackflowMailer/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            if 200 <= r.status < 300:
                return True, "resend"
            return False, f"resend http {r.status}"
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", "ignore")[:160]
        except Exception:
            pass
        return False, f"resend http {e.code}: {detail}"
    except Exception as e:  # noqa: BLE001
        return False, f"resend error: {type(e).__name__}: {e}"


def send_email(to: str, subject: str, text: str) -> tuple[bool, str]:
    """发送纯文本邮件。返回 (成功?, 通道/原因)。"""
    if not to:
        return False, "空收件人"
    mode = backend()
    if mode == "none":
        return False, "邮件服务未配置"
    if mode == "outbox":
        return _send_outbox(to, subject, text)
    if mode == "smtp":
        return _send_smtp(to, subject, text)
    if mode == "resend":
        return _send_resend(to, subject, text)
    return False, f"未知发信方式：{mode}"
