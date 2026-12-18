"""路由：对局记录（FR-U11b / 八章 /api/runs）

一局探索可有多个快照；run 存结果，run_snapshot 存序列（order_seq 由服务端分配）。
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from deps import require_login, assert_snapshot_owner
from models import Run, RunSnapshot, RunStatus, Snapshot

router = APIRouter(prefix="/api/runs", tags=["runs"])


@router.post("", status_code=201)
def create_run(user=Depends(require_login), db: Session = Depends(get_db)):
    """新建一局（FR-U11b）。状态 active。"""
    run = Run(user_id=user.user_id, status=RunStatus.ACTIVE)
    db.add(run)
    db.commit()
    db.refresh(run)
    return {"run_id": run.run_id, "status": run.status.value}


@router.post("/{run_id}/snapshots", status_code=201)
def attach_snapshot(
    run_id: int,
    snapshot_id: int,
    user=Depends(require_login),
    db: Session = Depends(get_db),
):
    """把已保存快照挂到本局（八章定义）。校验 run 与 snapshot 同属当前用户。"""
    run = db.get(Run, run_id)
    if run is None or run.user_id != user.user_id:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "对局不存在"})
    snap = db.get(Snapshot, snapshot_id)
    if snap is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "局面不存在"})
    assert_snapshot_owner(snap, user.user_id)

    exists = db.query(RunSnapshot).filter(
        RunSnapshot.run_id == run_id, RunSnapshot.snapshot_id == snapshot_id).first()
    if exists:
        return {"run_id": run_id, "snapshot_id": snapshot_id, "order_seq": exists.order_seq}

    # 自评审 P-43：count()+1 在多端并发下会拿到同一序号。
    # 现在取 max(seq)+1，并对 (run_id, order_seq) 唯一约束做冲突重试。
    from sqlalchemy import func
    from sqlalchemy.exc import IntegrityError
    for _ in range(5):
        current = db.query(func.max(RunSnapshot.order_seq)).filter(
            RunSnapshot.run_id == run_id).scalar() or 0
        seq = current + 1
        db.add(RunSnapshot(run_id=run_id, snapshot_id=snapshot_id, order_seq=seq))
        try:
            db.commit()
            return {"run_id": run_id, "snapshot_id": snapshot_id, "order_seq": seq}
        except IntegrityError:
            db.rollback()
            # 序号被并发抢走 → 重算；若是同一快照已挂上，则返回已有记录
            again = db.query(RunSnapshot).filter(
                RunSnapshot.run_id == run_id,
                RunSnapshot.snapshot_id == snapshot_id).first()
            if again:
                return {"run_id": run_id, "snapshot_id": snapshot_id,
                        "order_seq": again.order_seq}
    raise HTTPException(409, detail={"code": "ORDER_CONFLICT",
                                     "message": "并发挂载冲突，请重试"})


@router.get("/{run_id}")
def get_run(run_id: int, user=Depends(require_login), db: Session = Depends(get_db)):
    run = db.get(Run, run_id)
    if run is None or run.user_id != user.user_id:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "对局不存在"})
    seq = db.query(RunSnapshot).filter(RunSnapshot.run_id == run_id).order_by(
        RunSnapshot.order_seq).all()
    return {
        "run_id": run.run_id,
        "status": run.status.value,
        "outcome_layer": run.outcome_layer,
        "outcome_score": run.outcome_score,
        "outcome_ending": run.outcome_ending,
        "snapshots": [{"snapshot_id": s.snapshot_id, "order_seq": s.order_seq} for s in seq],
    }


@router.post("/{run_id}/settle")
def settle_run(
    run_id: int,
    outcome_layer: int,
    outcome_score: int,
    outcome_ending: str = "",
    user=Depends(require_login),
    db: Session = Depends(get_db),
):
    """结算本局（Run 状态机 active → settled）。终态不可回跳。"""
    run = db.get(Run, run_id)
    if run is None or run.user_id != user.user_id:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "对局不存在"})
    if run.status == RunStatus.SETTLED:
        return {"run_id": run_id, "status": run.status.value, "idempotent": True}
    run.status = RunStatus.SETTLED
    run.outcome_layer = outcome_layer
    run.outcome_score = outcome_score
    run.outcome_ending = outcome_ending or None
    db.commit()
    return {"run_id": run_id, "status": run.status.value}
