"""保存幂等：content_hash 的规范化规则（B04）。

自评审 C-13 / P-40 修正：此前只有识别任务幂等，`POST /api/snapshots` 双击/重试会产生两条相同局面。

规范化规则（v1，写进接口契约，改动需升 SCHEMA 版本）：
1. 字段按**字典序**排序；
2. `null` 原样保留（不省略），区分「没填」与「填 0」；
3. 浮点统一 `round(x, 3)` 后再序列化，避免 6 与 6.0000001 被当成不同局面；
4. 字符串保留原样（含空格），不做 trim —— trim 属于输入校验层，不是哈希层；
5. JSON 序列化固定 `sort_keys=True`、无空格分隔符、UTF-8、`ensure_ascii=False`；
6. 参与哈希的字段集合与 `input_schema_version` 绑定，新增字段必须升版本。
"""
import hashlib
import json
from typing import Any

INPUT_SCHEMA_VERSION = "snap-v2"  # v2：action 改名 action_point

# 参与内容指纹的字段（顺序无关，序列化时排序）
HASH_FIELDS = (
    "theme_version", "difficulty", "squad", "region_id",
    "target_hp", "hope", "originium", "action_point", "ending_progress_json",
)


def _normalize(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, 3)
    if isinstance(value, dict):
        return {k: _normalize(v) for k, v in sorted(value.items())}
    if isinstance(value, list):
        return [_normalize(v) for v in value]
    return value


def content_hash(payload: Any) -> str:
    """对局面载荷计算稳定指纹。payload 可以是 Pydantic 模型或 dict。"""
    data = payload.model_dump() if hasattr(payload, "model_dump") else dict(payload)
    canon = {k: _normalize(data.get(k)) for k in sorted(HASH_FIELDS)}
    blob = json.dumps({"v": INPUT_SCHEMA_VERSION, "d": canon},
                      sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()
