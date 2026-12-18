"""登录失败锁定：同一「IP + 账号」连续失败 5 次，锁 15 分钟。

## 为什么不按账号锁

只按账号锁的话，别人只要故意输错 5 次就能把你的号锁死（拒绝服务），
成本几乎为零。按「IP + 账号」组合锁，攻击者只能锁住自己那台机器，
你换个网络照样能登。

## 为什么不落库

这是防爆破的临时状态，进程重启清零完全可以接受；
落库反而会引入额外写入和清理负担。多实例部署时要换 Redis（同 ratelimit）。
"""
import threading
import time

THRESHOLD = 5           # 连续失败几次开始锁
WINDOW = 15 * 60        # 锁多久（秒）

_fails: dict[str, list] = {}     # key -> [失败次数, 首次失败时间]
_lock = threading.Lock()


def _key(ip: str, nick: str) -> str:
    return f"{ip}|{nick.lower()}"


def check(ip: str, nick: str, max_lock: int | None = None) -> int:
    """返回剩余锁定秒数；0 表示没锁。

    `max_lock` 用来给管理员账号封顶：管理员被锁 15 分钟等于「站挂了」，
    所以给他最多等 1 分钟，其余账号仍按 15 分钟。
    """
    now = time.monotonic()
    with _lock:
        rec = _fails.get(_key(ip, nick))
        if not rec:
            return 0
        count, first = rec
        if now - first > WINDOW:
            _fails.pop(_key(ip, nick), None)
            return 0
        if count < THRESHOLD:
            return 0
        remain = max(1, int(WINDOW - (now - first)) + 1)
        if max_lock:
            remain = min(remain, max_lock)
        return remain


def fail(ip: str, nick: str) -> int:
    """记一次失败，返回当前失败次数。"""
    now = time.monotonic()
    k = _key(ip, nick)
    with _lock:
        rec = _fails.get(k)
        if not rec or now - rec[1] > WINDOW:
            _fails[k] = [1, now]
            return 1
        rec[0] += 1
        return rec[0]


def clear(ip: str, nick: str):
    with _lock:
        _fails.pop(_key(ip, nick), None)


def reset():
    """测试用。"""
    with _lock:
        _fails.clear()
