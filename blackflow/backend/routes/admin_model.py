"""路由：模型版本与灰度（FR-M03，仅 admin）

灰度比例落 model_version.gray_ratio；放量/回滚判据登记在 PRD Q-08。
所有写操作落 admin_audit_log（PRD B29）。
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from deps import require_admin
from models import ModelVersion, AdminAuditLog
from schemas import ModelVersionIn, ModelVersionPatch

router = APIRouter(prefix="/api/admin/model-versions", tags=["admin"])


@router.get("")
def list_model_versions(admin=Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.query(ModelVersion).all()
    return [
        {"model_version_id": r.model_version_id, "name": r.name, "kind": r.kind,
         "gray_ratio": r.gray_ratio, "is_active": r.is_active}
        for r in rows
    ]


@router.post("", status_code=201)
def create_model_version(
    payload: ModelVersionIn,
    admin=Depends(require_admin),
    db: Session = Depends(get_db),
):
    """登记新模型版本（FR-M03）。同一时间只允许一个 is_active=1 的同 kind 版本。"""
    if db.query(ModelVersion).filter(ModelVersion.name == payload.name).first():
        raise HTTPException(409, detail={"code": "NAME_TAKEN", "message": "版本名已存在"})
    if payload.is_active:
        db.query(ModelVersion).filter(
            ModelVersion.kind == payload.kind,
            ModelVersion.is_active == 1,
        ).update({"is_active": 0})
    row = ModelVersion(**payload.model_dump())
    db.add(row)
    db.flush()
    db.add(AdminAuditLog(admin_user_id=admin.user_id, action="create_model_version",
                         target_table="model_version", target_id=str(row.model_version_id)))
    db.commit()
    return {"model_version_id": row.model_version_id, "name": row.name,
            "gray_ratio": row.gray_ratio, "is_active": row.is_active}


@router.patch("/{model_version_id}")
def patch_gray_ratio(
    model_version_id: int,
    payload: ModelVersionPatch,
    admin=Depends(require_admin),
    db: Session = Depends(get_db),
):
    """调整灰度比例 / 启用状态（FR-M03）。"""
    row = db.get(ModelVersion, model_version_id)
    if row is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "版本不存在"})
    data = payload.model_dump(exclude_unset=True)
    if data.get("is_active") == 1:
        db.query(ModelVersion).filter(
            ModelVersion.kind == row.kind,
            ModelVersion.model_version_id != model_version_id,
        ).update({"is_active": 0})
    for k, v in data.items():
        setattr(row, k, v)
    db.add(AdminAuditLog(admin_user_id=admin.user_id, action="patch_model_version",
                         target_table="model_version", target_id=str(model_version_id),
                         detail_json=str(data)))
    db.commit()
    return {"model_version_id": row.model_version_id, "gray_ratio": row.gray_ratio,
            "is_active": row.is_active}
