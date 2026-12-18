"""决策引擎：带行动力预算的 Beam Search（替换原 mock 评分）。

对齐 PRD 附录 B：
    V(n) = w1·资源期望 + w2·战力增益 + w3·(-风险) + w4·VOI信息价值 + w5·目标相关度 − w6·行动力成本

- 地图按「图」建模：node 为节点，node_edge 为连接边；
- 搜索从 snapshot.current_node_id 出发，在行动力预算内扩展路径，不重复访问节点；
- 保留 beam_width 条最优前缀，最终输出 Top-K 完整路径。

设计取舍：
1. 不用递归 DFS 是因为黑流树海的图可能有环路，DFS 需要 visited 且易爆栈；BFS+beam 更可控。
2. 每条边消耗 1 点行动力（PRD 未给出边权，作为可配置常量 EDGE_COST，登记为待确认项）。
3. 图为空时**返回 None 而不是伪造路线** —— 宁可报错，也不给假建议。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from models import Node, NodeEdge, RouteMode

# 每走一条边消耗的行动力（PRD 未定义边权，集中在此便于后续调整）
EDGE_COST = 1

# 各节点类型的五维价值（资源, 战力, 风险, 信息, 目标相关），取值 0–1，见 PRD 附录 A/B
NODE_VALUE: Dict[str, Tuple[float, float, float, float, float]] = {
    # 与前端 web/js/node-data.js 的 window.NODE_DATA.value 保持一致（27 种节点）
    "作战":       (0.35, 0.70, 0.45, 0.05, 0.30),
    "紧急作战":   (0.50, 0.90, 0.75, 0.05, 0.40),
    "险路恶敌":   (0.65, 1.00, 0.90, 0.05, 0.55),
    "补给品":     (0.70, 0.10, 0.05, 0.05, 0.20),
    "安全屋":     (0.45, 0.35, 0.00, 0.10, 0.25),
    "休闲娱乐":   (0.30, 0.20, 0.05, 0.10, 0.15),
    "不期而遇":   (0.35, 0.25, 0.25, 0.40, 0.20),
    "误入奇境":   (0.45, 0.30, 0.45, 0.55, 0.25),
    "诡意行商":   (0.30, 0.45, 0.10, 0.15, 0.30),
    "羽瞰点":     (0.05, 0.05, 0.00, 1.00, 0.20),
    "曲折密道":   (0.20, 0.15, 0.30, 0.60, 0.20),
    "应急助力":   (0.25, 0.30, 0.05, 0.10, 0.20),
    "理想源":     (0.40, 0.40, 0.20, 0.20, 0.35),
    "居民据点":   (0.50, 0.20, 0.10, 0.15, 0.25),
    "险路尽头":   (0.80, 0.60, 0.60, 0.10, 0.70),
    "险路小径":   (0.55, 0.35, 0.25, 0.25, 0.60),
    "林间空地":   (0.05, 0.02, 0.00, 0.05, 0.05),
    "得偿所愿":   (0.60, 0.25, 0.05, 0.10, 0.40),
    "起点":       (0.00, 0.00, 0.00, 0.00, 0.00),
    "未知的凶戾": (0.38, 0.55, 0.50, 0.10, 0.30),
    "未知的诡秘": (0.35, 0.20, 0.28, 0.45, 0.25),
    "流窜“居民”": (0.30, 0.45, 0.40, 0.10, 0.20),
    "命运所指":   (0.60, 0.40, 0.50, 0.20, 0.85),
    "失与得":     (0.45, 0.25, 0.35, 0.35, 0.25),
    "先行一步":   (0.30, 0.25, 0.10, 0.45, 0.20),
    "安全的角落": (0.35, 0.25, 0.00, 0.15, 0.20),
    "秘境行商":   (0.35, 0.55, 0.15, 0.20, 0.35),
}
DEFAULT_VALUE = (0.25, 0.25, 0.30, 0.15, 0.20)

# 目标模式对应的六维权重 (资源, 战力, 风险, 信息, 目标, 成本)
MODE_WEIGHTS: Dict[str, Tuple[float, float, float, float, float, float]] = {
    # 稳健通关：风险权重上调（0.28→0.45）。原因：演示发现 0.28 时
    # 「险路恶敌」的战力收益盖过风险扣分，稳健模式也会推荐 Boss 节点，语义错误。
    "safe_clear":      (0.20, 0.18, 0.45, 0.07, 0.12, 0.10),
    "efficient_score": (0.30, 0.22, 0.12, 0.12, 0.24, 0.06),
    "ending_chase":    (0.16, 0.20, 0.14, 0.14, 0.40, 0.06),
    "speedrun":        (0.10, 0.20, 0.10, 0.10, 0.35, 0.35),
    # 与前端 planner.js 的 customW [22,22,25,12,19,10] 归一化一致
    "custom":          (0.20, 0.20, 0.2273, 0.1091, 0.1727, 0.0909),
}


@dataclass
class PathState:
    path: List[int]                       # 节点 id 序列
    spent: int = 0                        # 已消耗行动力
    score: float = 0.0                    # 累计价值
    visited: set = field(default_factory=set)


def _node_score(node_type: str, weights: Tuple[float, ...]) -> float:
    res, pw, risk, voi, goal = NODE_VALUE.get(node_type, DEFAULT_VALUE)
    w1, w2, w3, w4, w5, w6 = weights
    return w1 * res + w2 * pw - w3 * risk + w4 * voi + w5 * goal - w6 * EDGE_COST * 0.1


def _build_graph(nodes: List[Node], edges: List[NodeEdge]):
    adj: Dict[int, List[int]] = {n.node_id: [] for n in nodes}
    for e in edges:
        if e.from_node_id in adj and e.to_node_id in adj:
            adj[e.from_node_id].append(e.to_node_id)
    return adj


def search_paths(
    nodes: List[Node],
    edges: List[NodeEdge],
    start_node_id: Optional[int],
    action_budget: int,
    mode: str = "safe_clear",
    top_k: int = 3,
    beam_width: int = 8,
    max_depth: int = 12,
    weights_override: Optional[Dict[str, float]] = None,
) -> Optional[List[PathState]]:
    """在行动力预算内搜索最优路径。图为空或无边时返回 None。

    weights_override：自定义权重（仅 pro），键为 resource/power/risk/voi/goal/cost，
    未提供的键回落到该模式的默认权重。自评审 C-06：此前 custom 权重完全没用上。
    """
    if not nodes:
        return None
    adj = _build_graph(nodes, edges)
    if not any(adj.values()):
        return None  # 没有边 = 不成图，无法规划

    by_id = {n.node_id: n for n in nodes}
    start = start_node_id if start_node_id in by_id else None
    if start is None:
        # 没记录当前位置时，取第一个「已探索」节点，否则取最小 id
        explored = [n.node_id for n in nodes if n.state == "explored"]
        start = explored[0] if explored else min(by_id)

    weights = MODE_WEIGHTS.get(mode, MODE_WEIGHTS["custom"])
    if weights_override:
        base = list(weights)
        keys = ("resource", "power", "risk", "voi", "goal", "cost")
        for i, k in enumerate(keys):
            if k in weights_override:
                base[i] = float(weights_override[k])
        total = sum(base) or 1.0
        weights = tuple(v / total for v in base)  # 归一化，避免量纲不同导致偏置
    beam: List[PathState] = [PathState(path=[start], visited={start})]
    finished: List[PathState] = []

    for _ in range(max_depth):
        nxt: List[PathState] = []
        for st in beam:
            cur = st.path[-1]
            expanded = False
            for nb in adj.get(cur, []):
                if nb in st.visited:
                    continue
                if st.spent + EDGE_COST > action_budget:
                    continue
                ntype = by_id[nb].node_type or ""
                ns = PathState(
                    path=st.path + [nb],
                    spent=st.spent + EDGE_COST,
                    score=st.score + _node_score(ntype, weights),
                    visited=set(st.visited) | {nb},
                )
                nxt.append(ns)
                expanded = True
            if not expanded and len(st.path) > 1:
                finished.append(st)  # 走不动了 → 一条完整路径
        if not nxt:
            break
        nxt.sort(key=lambda x: x.score, reverse=True)
        beam = nxt[:beam_width]

    finished.extend(beam)
    # 去重（同一路径只留一条）并按得分排序
    seen, uniq = set(), []
    for st in sorted(finished, key=lambda x: x.score, reverse=True):
        key = tuple(st.path)
        if key in seen or len(st.path) < 2:
            continue
        seen.add(key)
        uniq.append(st)

    return uniq[:top_k] if uniq else None


def describe(route_nodes: List[Node]) -> Tuple[str, str]:
    """生成「为什么推荐」与「风险提示」，全部来自真实路径节点类型。"""
    types = [n.node_type or "未知" for n in route_nodes]
    risky = [t for t in types if t in ("紧急作战", "险路恶敌", "误入奇境")]
    gains = [t for t in types if t in ("补给品", "安全屋", "应急助力", "理想源")]
    info = [t for t in types if t in ("羽瞰点", "曲折密道")]

    parts = [f"路径共 {len(types)} 步：" + " → ".join(types)]
    if gains:
        parts.append(f"含 {len(gains)} 个续航/补给节点（{', '.join(gains)}），行动力压力可控")
    if info:
        parts.append(f"含 {len(info)} 个信息节点（{', '.join(info)}），可提前开图降低盲走")
    explanation = "；".join(parts) + "。"

    risk = "无高难节点" if not risky else (
        f"含 {len(risky)} 个高风险节点（{', '.join(risky)}），需评估战力是否足够")
    return explanation, risk
