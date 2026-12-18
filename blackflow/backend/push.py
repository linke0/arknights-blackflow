"""Server酱（微信推送）：把「管理员要处理的事」推到微信。

配置：环境变量 `BLACKFLOW_SERVERCHAN_KEY`（Server酱 Turbo 的 SendKey）。
没配置 / 测试环境下静默关闭：`notify()` 直接返回，不影响任何业务。

设计口径：
- **异步**：发送放在后台守护线程里，接口请求不等待微信服务器；
- **失败只打日志**：推送挂了不能让举报/申诉/纠错这些业务接口跟着报错；
- **标题短**：Server酱标题最佳 ≤ 32 字，正文截断到 2000 字符。
"""
import os
import threading
import urllib.parse
import urllib.request

from config import ENV

TITLE_MAX = 32
DESP_MAX = 2000
TIMEOUT = 8


def key() -> str:
    return os.getenv("BLACKFLOW_SERVERCHAN_KEY", "").strip()


def enabled() -> bool:
    return bool(key()) and ENV != "test"


def _send(k: str, title: str, desp: str) -> None:
    data = urllib.parse.urlencode({
        "title": (title or "黑流领航通知")[:TITLE_MAX],
        "desp": (desp or "")[:DESP_MAX],
    }).encode("utf-8")
    req = urllib.request.Request(f"https://sctapi.ftqq.com/{k}.send",
                                 data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            body = r.read().decode("utf-8", "ignore")[:200]
            print(f"[push] serverchan ok: {title} -> {body}")
    except Exception as e:  # noqa: BLE001 — 推送失败只记日志，不影响业务
        print(f"[push] serverchan failed: {type(e).__name__}: {e}")


def notify(title: str, desp: str = "") -> None:
    """异步推一条微信消息；未配置或测试环境直接忽略，永不抛异常。"""
    k = key()
    if not k or ENV == "test":
        return
    try:
        threading.Thread(target=_send, args=(k, title, desp), daemon=True).start()
    except Exception as e:  # noqa: BLE001 — 线程都起不来也不能连累业务
        print(f"[push] spawn failed: {type(e).__name__}: {e}")
