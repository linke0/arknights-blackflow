"""路由：纠错提交/审核（FR-U07/M02）"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from deps import get_user_id, require_admin, assert_snapshot_owner
from timeutil import utcnow
from models import Correction, CorrectionStatus, Snapshot, AdminAuditLog, User
from schemas import CorrectionCreate, CorrectionReviewIn
import push

router = APIRouter(prefix="/api", tags=["corrections"])


@router.post("/snapshots/{snapshot_id}/corrections", status_code=201)
def submit_correction(
    snapshot_id: int,
    payload: CorrectionCreate,
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    """提交训练纠错样本（FR-U07）。correction.status: 待审核。"""
    snap = db.get(Snapshot, snapshot_id)
    if snap is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "局面不存在"})
    assert_snapshot_owner(snap, user_id)

    c = Correction(
        snapshot_id=snapshot_id,
        field_path=payload.field_path,
        old_value=payload.old_value,
        new_value=payload.new_value,
        status=CorrectionStatus.PENDING,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    push.notify("【黑流领航】新的纠错待审核",
                f"纠错 #{c.correction_id}｜字段：{payload.field_path}\n"
                f"{str(payload.old_value)[:60]} → {str(payload.new_value)[:60]}")
    return {"correction_id": c.correction_id, "status": c.status.value}


@router.get("/corrections")
def list_corrections(
    status: str = "pending",
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """纠错列表（FR-M02，admin）。

    C-04：枚举列必须用枚举成员比较；直接传字符串会因绑定值不匹配而查不到。
    """
    try:
        wanted = CorrectionStatus(status)
    except ValueError:
        raise HTTPException(400, detail={"code": "BAD_STATUS",
                                         "message": f"状态只能是 {[s.value for s in CorrectionStatus]}"})
    rows = db.query(Correction).filter(Correction.status == wanted).all()
    return [
        {
            "correction_id": r.correction_id,
            "snapshot_id": r.snapshot_id,
            "field_path": r.field_path,
            "old_value": r.old_value,
            "new_value": r.new_value,
            "status": r.status.value,
        }
        for r in rows
    ]


@router.post("/corrections/{correction_id}/review")
def review_correction(
    correction_id: int,
    payload: CorrectionReviewIn,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """审核纠错（FR-M02，admin）。驳回必填 review_note。"""
    c = db.get(Correction, correction_id)
    if c is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "纠错不存在"})
    if payload.approve:
        c.status = CorrectionStatus.APPROVED
        c.reviewer_id = admin.user_id
        c.review_time = utcnow()
    else:
        if not payload.review_note:
            raise HTTPException(400, detail={"code": "REVIEW_NOTE_REQUIRED", "message": "驳回必填理由"})
        c.status = CorrectionStatus.REJECTED
        c.review_note = payload.review_note
        c.reviewer_id = admin.user_id
        c.review_time = utcnow()
    # 管理员写操作留审计（PRD B29）
    db.add(AdminAuditLog(admin_user_id=admin.user_id, action="review_correction",
                         target_table="correction", target_id=str(correction_id),
                         detail_json=f'{{"approve":{str(payload.approve).lower()}}}'))
    db.commit()
    return {"correction_id": c.correction_id, "status": c.status.value}
