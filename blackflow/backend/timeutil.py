"""时间工具：统一使用 naive UTC。

Python 3.12 起 `datetime.utcnow()` 被标记弃用；但项目列类型是无时区 DateTime，
直接换 `now(timezone.utc)` 会产生 tz-aware 值，与库里 naive 值比较会报错。
这里统一出口：取 UTC 再去掉 tzinfo，语义等价于旧的 utcnow，且不触发弃用告警。
"""
import datetime


def utcnow() -> datetime.datetime:
    """当前 UTC 时间（naive，与数据库列类型一致）。"""
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
