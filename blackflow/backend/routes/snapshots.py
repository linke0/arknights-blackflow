"""路由：局面保存/查询/确认/校正/分享/删除（FR-U03/U05/U06 + B21）"""
import datetime
from timeutil import utcnow

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from database import get_db
from deps import get_user_id, assert_snapshot_access
from idempotency import content_hash
from models import (Snapshot, SnapshotStatus, SnapshotShare, SharePermission, User)
from schemas import SnapshotCreate, SnapshotOut, SnapshotFieldsPatch, ShareIn

router = APIRouter(prefix="/api/snapshots", tags=["snapshots"])

# 确认闸门阈值（PRD B05）
CONF_THRESHOLD = 0.8


@router.post("", response_model=SnapshotOut, status_code=201)
def create_snapshot(
    payload: SnapshotCreate,
    response: Response,
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    """显式保存结构化局面（FR-U03）。游客不落库（B13）。

    幂等（B04 / P-40）：同用户 + 同内容指纹只保留一条；重复提交返回已存在的那条，
    并在响应头标记 `X-Idempotent-Replay: true`，避免双击产生重复局面。
    """
    if user_id == 0:
        raise HTTPException(401, detail={"code": "LOGIN_REQUIRED", "message": "游客局面不落库，请先登录"})

    ch = content_hash(payload)
    # 唯一索引是 (user_id, content_hash)，所以软删除的记录也必须一起看：
    # 若命中已删除的同内容局面，则「复活」它而不是插入第二条（否则撞唯一约束）。
    existing = db.query(Snapshot).filter(
        Snapshot.user_id == user_id,
        Snapshot.content_hash == ch,
    ).first()
    if existing is not None:
        if existing.deleted_at is not None:
            existing.deleted_at = None
            db.commit()
            db.refresh(existing)
        response.status_code = 200
        response.headers["X-Idempotent-Replay"] = "true"
        return existing

    snap = Snapshot(
        user_id=user_id,
        status=SnapshotStatus.RECOGNIZED,
        theme_version=payload.theme_version,
        difficulty=payload.difficulty,
        squad=payload.squad,
        region_id=payload.region_id,
        target_hp=payload.target_hp,
        hope=payload.hope,
        originium=payload.originium,
        action_point=payload.action_point,
        ending_progress_json=payload.ending_progress_json,
        content_hash=ch,
        # 手工录入 = 用户确认过的数据，整体置信度取 1.0（OCR 路径才写真实置信度）
        global_conf=1.0,
    )
    db.add(snap)
    db.commit()
    db.refresh(snap)
    return snap


@router.get("/{snapshot_id}", response_model=SnapshotOut)
def get_snapshot(
    snapshot_id: int,
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    snap = db.get(Snapshot, snapshot_id)
    if snap is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "局面不存在"})
    assert_snapshot_access(snap, user_id, db)
    return snap


@router.post("/{snapshot_id}/confirm", response_model=SnapshotOut)
def confirm_snapshot(
    snapshot_id: int,
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    """确认局面（FR-U05）：**四道闸门**，任一不满足即 409。

    自评审 C-05：原实现只查两个字段非空，低置信度/错误状态也能一路确认。
    """
    snap = db.get(Snapshot, snapshot_id)
    if snap is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "局面不存在"})
    assert_snapshot_access(snap, user_id, db, write=True)

    if snap.status == SnapshotStatus.CONFIRMED:
        return snap  # 幂等
    if snap.status != SnapshotStatus.RECOGNIZED:
        raise HTTPException(409, detail={"code": "BAD_STATE",
                                         "message": f"当前状态 {snap.status.value} 不可确认"})
    missing = [f for f in ("target_hp", "hope", "originium", "action_point")
               if getattr(snap, f) is None]
    if missing:
        raise HTTPException(409, detail={"code": "CONFIRM_BLOCKED",
                                         "message": f"必需字段缺失：{', '.join(missing)}"})
    if snap.global_conf is None or snap.global_conf < CONF_THRESHOLD:
        raise HTTPException(409, detail={
            "code": "LOW_CONFIDENCE",
            "message": f"整体置信度 {snap.global_conf} 低于阈值 {CONF_THRESHOLD}，请先校正",
        })
    if snap.action_point is not None and snap.action_point < 0:
        raise HTTPException(409, detail={"code": "BAD_FIELD", "message": "行动力不能为负"})

    snap.status = SnapshotStatus.CONFIRMED
    db.commit()
    db.refresh(snap)
    return snap


@router.patch("/{snapshot_id}/fields", response_model=SnapshotOut)
def patch_fields(
    snapshot_id: int,
    payload: SnapshotFieldsPatch,
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    """校正识别字段（FR-U06）：只更新传入字段。"""
    snap = db.get(Snapshot, snapshot_id)
    if snap is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "局面不存在"})
    assert_snapshot_access(snap, user_id, db, write=True)

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(snap, field, value)
    # 人工校正后视为高置信度（真实项目应按校正字段数重新加权）
    snap.global_conf = 1.0
    db.commit()
    db.refresh(snap)
    return snap


@router.delete("/{snapshot_id}", status_code=200)
def delete_snapshot(
    snapshot_id: int,
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    """软删除（B21）：只置 deleted_at，保留原图与纠错样本，不物理删除。"""
    snap = db.get(Snapshot, snapshot_id)
    if snap is None or snap.deleted_at is not None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "局面不存在"})
    if snap.user_id != user_id:
        raise HTTPException(403, detail={"code": "FORBIDDEN", "message": "仅所有者可删除"})
    snap.deleted_at = utcnow()
    db.commit()
    return {"snapshot_id": snapshot_id, "deleted": True}


@router.post("/{snapshot_id}/shares", status_code=201)
def create_share(
    snapshot_id: int,
    payload: ShareIn,
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    """分享局面（13.6 落地）：仅所有者可分享；不能分享给自己；重复分享覆盖权限。"""
    snap = db.get(Snapshot, snapshot_id)
    if snap is None or snap.deleted_at is not None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "局面不存在"})
    if snap.user_id != user_id:
        raise HTTPException(403, detail={"code": "FORBIDDEN", "message": "仅所有者可分享"})
    if payload.to_user_id == user_id:
        raise HTTPException(400, detail={"code": "SHARE_TO_SELF", "message": "不能分享给自己"})
    if db.get(User, payload.to_user_id) is None:
        raise HTTPException(404, detail={"code": "USER_NOT_FOUND", "message": "被分享用户不存在"})

    row = db.query(SnapshotShare).filter(
        SnapshotShare.snapshot_id == snapshot_id,
        SnapshotShare.to_user_id == payload.to_user_id,
    ).first()
    if row:
        row.permission = payload.permission
    else:
        row = SnapshotShare(snapshot_id=snapshot_id, from_user_id=user_id,
                            to_user_id=payload.to_user_id, permission=payload.permission)
        db.add(row)
    db.commit()
    return {"snapshot_id": snapshot_id, "to_user_id": payload.to_user_id,
            "permission": row.permission.value}


@router.get("/{snapshot_id}/shares")
def list_shares(
    snapshot_id: int,
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    """查看分享名单：仅所有者可看。"""
    snap = db.get(Snapshot, snapshot_id)
    if snap is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "局面不存在"})
    if snap.user_id != user_id:
        raise HTTPException(403, detail={"code": "FORBIDDEN", "message": "仅所有者可查看分享"})
    rows = db.query(SnapshotShare).filter(SnapshotShare.snapshot_id == snapshot_id).all()
    return [{"to_user_id": r.to_user_id, "permission": r.permission.value} for r in rows]


@router.delete("/{snapshot_id}/shares/{to_user_id}")
def revoke_share(
    snapshot_id: int,
    to_user_id: int,
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    """撤销分享。"""
    snap = db.get(Snapshot, snapshot_id)
    if snap is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "局面不存在"})
    if snap.user_id != user_id:
        raise HTTPException(403, detail={"code": "FORBIDDEN", "message": "仅所有者可撤销分享"})
    row = db.query(SnapshotShare).filter(
        SnapshotShare.snapshot_id == snapshot_id,
        SnapshotShare.to_user_id == to_user_id,
    ).first()
    if row is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "分享记录不存在"})
    db.delete(row)
    db.commit()
    return {"snapshot_id": snapshot_id, "to_user_id": to_user_id, "revoked": True}
