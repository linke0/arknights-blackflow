"""路由：词条查询与维护（FR-M01）

读侧对所有角色开放；写侧仅 admin，且每次写操作落 admin_audit_log（PRD B29）。
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from deps import require_admin
from models import Operator, Relic, Region, AdminAuditLog

router = APIRouter(prefix="/api/lexicon", tags=["lexicon"])

ENTITY_MODELS = {"operator": Operator, "relic": Relic, "region": Region}
ENTITY_FIELDS = {name: {c.name for c in m.__table__.columns} for name, m in ENTITY_MODELS.items()}

# 业务必填（DB 列可能为 nullable，但创建时必须提供）
REQUIRED_FIELDS = {
    "operator": ("name", "profession"),
    "relic": ("name",),
    "region": ("name", "layer"),
}


def _validate_payload(entity: str, model, payload: dict, partial: bool):
    """E6：写入前做字段级校验（列名 + 必填 + 类型），不再只过滤列名。

    `payload: dict` 绕过 Pydantic，所以这里手动兜底：
    - 未知字段 → 400 UNKNOWN_FIELD
    - 非空列缺值 → 400 MISSING_FIELD（partial=True 时跳过）
    - 类型不符 → 400 BAD_FIELD_TYPE
    """
    from sqlalchemy import Integer, String, Text, Float
    unknown = set(payload) - ENTITY_FIELDS[entity]
    if unknown:
        raise HTTPException(400, detail={"code": "UNKNOWN_FIELD",
                                         "message": f"未知字段：{sorted(unknown)}"})
    columns = {c.name: c for c in model.__table__.columns}
    if not partial:
        for name in REQUIRED_FIELDS.get(entity, ()):
            if name not in payload or payload.get(name) in (None, ""):
                raise HTTPException(400, detail={"code": "MISSING_FIELD",
                                                 "message": f"缺少必填字段：{name}"})
        for name, col in columns.items():
            if col.primary_key or col.nullable or col.default is not None:
                continue
            if name not in payload:
                raise HTTPException(400, detail={"code": "MISSING_FIELD",
                                                 "message": f"缺少必填字段：{name}"})
    for name, value in payload.items():
        col = columns[name]
        if value is None:
            if not col.nullable:
                raise HTTPException(400, detail={"code": "MISSING_FIELD",
                                                 "message": f"字段 {name} 不允许为空"})
            continue
        ok = True
        if isinstance(col.type, Integer):
            ok = isinstance(value, int) and not isinstance(value, bool)
        elif isinstance(col.type, (String, Text)):
            ok = isinstance(value, str)
        elif isinstance(col.type, Float):
            ok = isinstance(value, (int, float)) and not isinstance(value, bool)
        if not ok:
            raise HTTPException(400, detail={"code": "BAD_FIELD_TYPE",
                                             "message": f"字段 {name} 类型不符，期望 {col.type}"})
PK_NAME = {name: list(m.__table__.primary_key.columns)[0].name for name, m in ENTITY_MODELS.items()}


def _model_or_400(entity: str):
    if entity not in ENTITY_MODELS:
        raise HTTPException(400, detail={"code": "UNKNOWN_ENTITY",
                                         "message": f"未知词条类型，支持：{list(ENTITY_MODELS)}"})
    return ENTITY_MODELS[entity]


@router.get("/{entity}")
def query_lexicon(entity: str, db: Session = Depends(get_db)):
    model = _model_or_400(entity)
    rows = db.query(model).all()
    return [{c.name: getattr(r, c.name) for c in model.__table__.columns} for r in rows]


@router.post("/{entity}", status_code=201)
def create_lexicon(
    entity: str,
    payload: dict,
    admin=Depends(require_admin),
    db: Session = Depends(get_db),
):
    """新增词条（FR-M01，admin）。只接受该表存在的字段，拒绝未知字段。"""
    model = _model_or_400(entity)
    _validate_payload(entity, model, payload, partial=False)
    row = model(**payload)
    db.add(row)
    db.flush()
    db.add(AdminAuditLog(admin_user_id=admin.user_id, action="create_lexicon",
                         target_table=entity, target_id=str(getattr(row, PK_NAME[entity])),
                         detail_json=None))
    db.commit()
    return {"entity": entity, "id": getattr(row, PK_NAME[entity])}


@router.patch("/{entity}/{entity_id}")
def update_lexicon(
    entity: str,
    entity_id: int,
    payload: dict,
    admin=Depends(require_admin),
    db: Session = Depends(get_db),
):
    """修改词条（FR-M01，admin）。未知字段拒绝；写审计日志（PRD B29）。"""
    model = _model_or_400(entity)
    _validate_payload(entity, model, payload, partial=True)
    row = db.get(model, entity_id)
    if row is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "词条不存在"})
    for k, v in payload.items():
        setattr(row, k, v)
    db.add(AdminAuditLog(admin_user_id=admin.user_id, action="update_lexicon",
                         target_table=entity, target_id=str(entity_id), detail_json=None))
    db.commit()
    return {"entity": entity, "id": entity_id, "updated_fields": list(payload)}
