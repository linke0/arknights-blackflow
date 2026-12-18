"""路由：导图 / 路线推荐 / 采纳 / 改线 / 收藏（FR-U03b/U04/U08/U09/U10）

v3.1 修正（自评审 C-06/C-07）：
- 推荐前必须 status=confirmed（未确认不给建议）；
- action=0 返回 409 ACTION_EXHAUSTED（对应 B02 追猎战提示），不再误报「图没准备好」；
- current_node_id 缺失/非法返回 422 NODE_NOT_SET，不再静默挑一个节点当起点；
- custom 权重仅 pro 可用，且真正参与计算；
- 导图时若已有路线引用节点，默认拒绝并要求 force，避免 FK RESTRICT 打到 500。
"""
import hashlib
import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from deps import get_user_id, assert_snapshot_access, require_login, has_pro_access
from engine import (search_paths, describe, NODE_VALUE, DEFAULT_VALUE, EDGE_COST)
from models import (Snapshot, SnapshotStatus, Node, NodeEdge, Route, RouteStep,
                    RouteStatus, User)
from schemas import RouteRecommendIn, RouteOut, GraphIn

router = APIRouter(prefix="/api", tags=["routes"])

DEFAULT_MODEL_VERSION = "rec-v1"
DEFAULT_RULE_VERSION = "rule-2026.10"


def _weight_hash(mode: str, weights: str, model_version: str, rule_version: str) -> str:
    raw = f"{mode}:{weights or ''}:{model_version}:{rule_version}"
    return hashlib.sha256(raw.encode()).hexdigest()


def _parse_weights(raw: str | None, mode: str, user: User | None, db: Session) -> dict | None:
    """校验自定义权重：需 pro 能力（后台授予或赞助），值必须是 0–1 的数值字典。"""
    if not raw:
        return None
    if not has_pro_access(user, db):
        raise HTTPException(403, detail={"code": "PRO_REQUIRED",
                                         "message": "自定义权重需 pro 能力：后台授予或一次性赞助"})
    try:
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError
        allowed = {"resource", "power", "risk", "voi", "goal", "cost"}
        clean = {}
        for k, v in data.items():
            if k not in allowed:
                raise HTTPException(400, detail={"code": "BAD_WEIGHT_KEY", "message": f"未知权重项：{k}"})
            fv = float(v)
            if not (0.0 <= fv <= 1.0):
                raise HTTPException(400, detail={"code": "BAD_WEIGHT_VALUE",
                                                 "message": f"{k} 需在 0–1 之间"})
            clean[k] = fv
        return clean or None
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, detail={"code": "BAD_WEIGHTS", "message": "权重必须是 JSON 对象"})


@router.post("/snapshots/{snapshot_id}/graph")
def import_graph(
    snapshot_id: int,
    payload: GraphIn,
    force: bool = Query(False, description="已有路线引用节点时，是否清空路线后重建"),
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    """导入识别出的节点图（node + node_edge）。

    自评审 C-07：此前直接删 node 会被 route_step 的外键 RESTRICT 打回 500。
    现在：默认拒绝（409 GRAPH_LOCKED），传 force=true 才连同旧路线一起清空。
    """
    snap = db.get(Snapshot, snapshot_id)
    if snap is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "局面不存在"})
    assert_snapshot_access(snap, user_id, db, write=True)

    existing_routes = db.query(Route).filter(Route.snapshot_id == snapshot_id).count()
    if existing_routes and not force:
        raise HTTPException(409, detail={
            "code": "GRAPH_LOCKED",
            "message": f"该局面已有 {existing_routes} 条路线引用节点；如确认重建请带 force=true（会清空旧路线）",
        })
    if force and existing_routes:
        db.query(RouteStep).filter(RouteStep.route_id.in_(
            db.query(Route.route_id).filter(Route.snapshot_id == snapshot_id)
        )).delete(synchronize_session=False)
        db.query(Route).filter(Route.snapshot_id == snapshot_id).delete(synchronize_session=False)

    db.query(NodeEdge).filter(NodeEdge.snapshot_id == snapshot_id).delete()
    db.query(Node).filter(Node.snapshot_id == snapshot_id).delete()
    db.flush()

    idmap = {}
    for n in payload.nodes:
        row = Node(snapshot_id=snapshot_id, node_type=n.node_type, state=n.state,
                   marker_type=n.marker_type, pos_x=n.pos_x, pos_y=n.pos_y, conf=n.conf)
        db.add(row)
        db.flush()
        idmap[n.key] = row.node_id

    bad = [e for e in payload.edges if e.from_key not in idmap or e.to_key not in idmap]
    if bad:
        db.rollback()
        raise HTTPException(400, detail={"code": "BAD_EDGE",
                                         "message": f"边引用了不存在的节点：{bad[0].from_key}→{bad[0].to_key}"})
    for e in payload.edges:
        db.add(NodeEdge(snapshot_id=snapshot_id,
                        from_node_id=idmap[e.from_key], to_node_id=idmap[e.to_key]))

    if payload.current_key:
        if payload.current_key not in idmap:
            db.rollback()
            raise HTTPException(400, detail={"code": "BAD_CURRENT", "message": "current_key 不在节点列表中"})
        snap.current_node_id = idmap[payload.current_key]
    db.commit()
    return {"snapshot_id": snapshot_id, "nodes": len(idmap), "edges": len(payload.edges),
            "current_node_id": snap.current_node_id}


@router.post("/snapshots/{snapshot_id}/routes:recommend", response_model=list[RouteOut])
def recommend_routes(
    snapshot_id: int,
    payload: RouteRecommendIn,
    user_id: int = Depends(get_user_id),
    model_version: str = Query(default=DEFAULT_MODEL_VERSION),
    rule_version: str = Query(default=DEFAULT_RULE_VERSION),
    db: Session = Depends(get_db),
):
    """生成 Top-3 路线（FR-U04）。命中缓存（B06 全键）直接返回。"""
    snap = db.get(Snapshot, snapshot_id)
    if snap is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "局面不存在"})
    assert_snapshot_access(snap, user_id, db)

    # 闸门 1：必须已确认（C-06）
    if snap.status != SnapshotStatus.CONFIRMED:
        raise HTTPException(409, detail={"code": "SNAPSHOT_NOT_CONFIRMED",
                                         "message": f"局面状态为 {snap.status.value}，请先确认再求建议"})
    # 闸门 2：行动力为 0 → B02 追猎战，不再误报图问题
    if not snap.action_point:
        raise HTTPException(409, detail={
            "code": "ACTION_EXHAUSTED",
            "message": "行动力为 0，无法再移动。下一步将触发追猎战，请评估战力或使用非移动类战前增益（B02）。",
        })

    user = db.get(User, user_id) if user_id else None
    weights_override = _parse_weights(payload.weights, payload.mode.value, user, db)
    wh = _weight_hash(payload.mode.value, payload.weights or "", model_version, rule_version)

    cached = db.query(Route).filter(
        Route.snapshot_id == snapshot_id, Route.weight_hash == wh,
    ).order_by(Route.rank).all()
    if cached:
        return cached

    nodes = db.query(Node).filter(Node.snapshot_id == snapshot_id).all()
    edges = db.query(NodeEdge).filter(NodeEdge.snapshot_id == snapshot_id).all()
    if not nodes or not edges:
        raise HTTPException(422, detail={
            "code": "GRAPH_NOT_READY",
            "message": "该局面没有可用的节点图（无节点或无边），无法规划路线。"
                       "请先通过 POST /api/snapshots/{id}/graph 导入识别出的图。"})

    # 闸门 3：起点必须明确（C-06），不再静默兜底
    node_ids = {n.node_id for n in nodes}
    if snap.current_node_id is None:
        raise HTTPException(422, detail={"code": "NODE_NOT_SET",
                                         "message": "未记录当前所在节点，请先导图并设置 current_key"})
    if snap.current_node_id not in node_ids:
        raise HTTPException(422, detail={"code": "NODE_INVALID",
                                         "message": "当前节点不属于本局面，请重新导图"})

    paths = search_paths(
        nodes=nodes, edges=edges, start_node_id=snap.current_node_id,
        action_budget=snap.action_point, mode=payload.mode.value, top_k=3,
        weights_override=weights_override,
    )
    if not paths:
        raise HTTPException(409, detail={"code": "NO_REACHABLE_PATH",
                                         "message": "在当前行动力预算内没有可通行的路径"})

    by_id = {n.node_id: n for n in nodes}
    result = []
    for rank, st in enumerate(paths, start=1):
        path_nodes = [by_id[i] for i in st.path]
        explanation, risk_note = describe(path_nodes)
        route = Route(
            snapshot_id=snapshot_id, user_id=snap.user_id, mode=payload.mode, rank=rank,
            score=round(st.score, 4), explanation=explanation, risk_note=risk_note,
            weight_json=payload.weights, weight_hash=wh, status=RouteStatus.GENERATED,
        )
        db.add(route)
        db.flush()
        for seq, nd in enumerate(path_nodes, start=1):
            res, pw, risk, voi, goal = NODE_VALUE.get(nd.node_type or "", DEFAULT_VALUE)
            db.add(RouteStep(
                route_id=route.route_id, node_id=nd.node_id, step_index=seq,
                action_point_cost=0 if seq == 1 else EDGE_COST,
                expected_gain_low=round((res + pw) * 10, 2),
                expected_gain_high=round((res + pw) * 20, 2),
                fail_probability=round(risk * 0.8, 3),
                gain_note=f"{nd.node_type or '未知'}节点",
            ))
        result.append(route)
    db.commit()
    for r in result:
        db.refresh(r)
    return result


@router.get("/snapshots/{snapshot_id}/routes", response_model=list[RouteOut])
def list_routes(
    snapshot_id: int,
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    snap = db.get(Snapshot, snapshot_id)
    if snap is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "局面不存在"})
    assert_snapshot_access(snap, user_id, db)
    return db.query(Route).filter(Route.snapshot_id == snapshot_id).order_by(Route.rank).all()


def _get_owned_route(route_id: int, user_id: int, db: Session) -> Route:
    route = db.get(Route, route_id)
    if route is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "路线不存在"})
    snap = db.get(Snapshot, route.snapshot_id)
    if snap is not None:
        assert_snapshot_access(snap, user_id, db)
    return route


@router.post("/routes/{route_id}/choose", response_model=RouteOut)
def choose_route(
    route_id: int,
    chosen: bool,
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    route = _get_owned_route(route_id, user_id, db)
    route.status = RouteStatus.CHOSEN if chosen else RouteStatus.IGNORED
    db.commit()
    db.refresh(route)
    return route


@router.post("/routes/{route_id}/edit", response_model=RouteOut)
def edit_route(
    route_id: int,
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    """改线（FR-U09）：新建 route(is_edited=1) 并**复制步骤**，原路线不变。

    自评审 C-07：此前新路线没有 steps，前端拿到空路线。
    """
    src = _get_owned_route(route_id, user_id, db)
    new_route = Route(
        snapshot_id=src.snapshot_id, user_id=src.user_id, mode=src.mode, rank=src.rank,
        score=src.score, status=RouteStatus.GENERATED, is_edited=1,
        parent_route_id=src.route_id, weight_hash=src.weight_hash,
    )
    db.add(new_route)
    db.flush()
    for st in db.query(RouteStep).filter(RouteStep.route_id == src.route_id).all():
        db.add(RouteStep(route_id=new_route.route_id, node_id=st.node_id, step_index=st.step_index,
                         action_point_cost=st.action_point_cost,
                         expected_gain_low=st.expected_gain_low,
                         expected_gain_high=st.expected_gain_high,
                         fail_probability=st.fail_probability, gain_note=st.gain_note))
    db.commit()
    db.refresh(new_route)
    return new_route


@router.post("/routes/{route_id}/favorite", response_model=RouteOut)
def favorite_route(
    route_id: int,
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    route = _get_owned_route(route_id, user_id, db)
    route.is_favorited = 1
    db.commit()
    db.refresh(route)
    return route
