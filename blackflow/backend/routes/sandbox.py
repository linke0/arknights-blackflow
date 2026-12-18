"""路由：沙盘推演（FR-U13，仅 pro / admin）

沙盘局面落 snapshot 记录，is_sandbox=1；不计入统计、不参与训练回流（PRD P4）。
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from deps import require_pro, assert_snapshot_owner
from models import Snapshot, SnapshotStatus, Route
from schemas import SnapshotCreate, SnapshotOut

router = APIRouter(prefix="/api/sandboxes", tags=["sandbox"])


@router.post("", response_model=SnapshotOut, status_code=201)
def create_sandbox(
    payload: SnapshotCreate,
    user=Depends(require_pro),
    db: Session = Depends(get_db),
):
    """创建沙盘局面（FR-U13）。is_sandbox=1，不计入统计与训练。

    权限：role=pro/admin，或存在未撤销的赞助记录（v3.3）。
    """

    snap = Snapshot(
        user_id=user.user_id,
        status=SnapshotStatus.CONFIRMED,  # 沙盘由用户手工构造，直接视为已确认
        is_sandbox=1,
        theme_version=payload.theme_version,
        difficulty=payload.difficulty,
        squad=payload.squad,
        region_id=payload.region_id,
        target_hp=payload.target_hp,
        hope=payload.hope,
        originium=payload.originium,
        action_point=payload.action_point,
        ending_progress_json=payload.ending_progress_json,
    )
    db.add(snap)
    db.commit()
    db.refresh(snap)
    return snap


@router.post("/{snapshot_id}/routes:compare")
def compare_routes(
    snapshot_id: int,
    route_ids: list[int],
    user=Depends(require_pro),
    db: Session = Depends(get_db),
):
    """对比沙盘路线（FR-U13）。返回各路线关键指标并列出最优项。"""
    snap = db.get(Snapshot, snapshot_id)
    if snap is None or snap.is_sandbox != 1:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "沙盘局面不存在"})
    assert_snapshot_owner(snap, user.user_id)

    if not route_ids:
        raise HTTPException(400, detail={"code": "EMPTY_SET", "message": "至少给一条路线"})
    if len(route_ids) > 5:
        raise HTTPException(400, detail={"code": "TOO_MANY", "message": "单次最多对比 5 条"})

    routes = db.query(Route).filter(
        Route.route_id.in_(route_ids), Route.snapshot_id == snapshot_id).all()
    if len(routes) != len(set(route_ids)):
        raise HTTPException(404, detail={"code": "ROUTE_NOT_FOUND", "message": "部分路线不属于该沙盘"})

    items = [
        {"route_id": r.route_id, "mode": r.mode.value, "score": r.score,
         "fail_probability_note": r.risk_note}
        for r in routes
    ]
    best = max(items, key=lambda x: (x["score"] or 0)) if items else None
    return {"snapshot_id": snapshot_id, "routes": items,
            "best_route_id": best["route_id"] if best else None}
