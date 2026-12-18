"""赞助与权益路由（v3.3）

规则：**一次性赞助本站即获得 pro 能力，不按订阅续费、不自动到期**。
- 用户侧只能查自己的权益（GET /api/me/entitlements）；
- 赞助记录由后台登记（真实项目对接支付回调，本期由管理员代录）；
- 撤销即失去 pro 能力，不删记录（保留审计链）。
"""
import datetime
from timeutil import utcnow

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import get_db
from deps import require_login, require_admin, require_super, has_pro_access
from models import User, Sponsorship, AdminAuditLog

router = APIRouter(prefix="/api", tags=["sponsorship"])


class SponsorIn(BaseModel):
    user_id: int
    level: int = Field(1, ge=1, le=3, description="赞助档位，仅作展示与统计，不影响能力")
    source: str = Field("sponsorship", description="sponsorship=有偿赞助 / admin_grant=后台赠送")


@router.get("/me/entitlements")
def my_entitlements(user: User = Depends(require_login), db: Session = Depends(get_db)):
    """我的能力与来源（前端据此显示/隐藏沙盘与权重滑条）。"""
    vip = db.query(Sponsorship).filter(Sponsorship.user_id == user.user_id,
                               Sponsorship.revoked_at.is_(None)).first()
    sources = []
    if user.role in ("pro", "admin"):
        sources.append(f"role:{user.role}")
    if vip is not None:
        sources.append(f"sponsorship:level{vip.level}")
    return {
        "pro": has_pro_access(user, db),
        "role": user.role,
        "sources": sources,
        "sponsorship": None if vip is None else {
            "level": vip.level,
            "source": vip.source,
            "granted_at": vip.create_time.isoformat() if vip.create_time else None,
        },
    }


@router.post("/admin/sponsorships", status_code=201)
def grant_sponsorship(
    payload: SponsorIn,
    admin: User = Depends(require_super),
    db: Session = Depends(get_db),
):
    """登记赞助（仅超管）。同一用户只保留一条记录，重复登记为幂等更新。

    v3.5 统一口径：**不修改 user.role**。pro 能力只由 sponsorship 表决定
    （管理员授予的 role=pro 仍然有效，两条来源互不覆盖、互不改写）。
    """
    target = db.get(User, payload.user_id)
    if target is None:
        raise HTTPException(404, detail={"code": "USER_NOT_FOUND", "message": "用户不存在"})
    if target.role == "admin" or target.is_super:
        raise HTTPException(400, detail={"code": "IS_ADMIN", "message": "管理员账号不需要登记赞赏"})
    if payload.source not in ("sponsorship", "admin_grant"):
        raise HTTPException(400, detail={"code": "BAD_SOURCE",
                                         "message": "source 只能是 sponsorship / admin_grant"})

    row = db.query(Sponsorship).filter(Sponsorship.user_id == payload.user_id).first()
    if row is None:
        row = Sponsorship(user_id=payload.user_id, level=payload.level, points=0,
                  source=payload.source)
        db.add(row)
    else:
        # 重新赞助/撤销后恢复：清空 revoked_at 即重新生效
        row.level = payload.level
        row.source = payload.source
        row.revoked_at = None
    db.flush()
    db.add(AdminAuditLog(admin_user_id=admin.user_id, action="grant_sponsorship",
                         target_table="sponsorship", target_id=str(row.vip_id),
                         detail_json=f'{{"user_id":{payload.user_id},"level":{payload.level}}}'))
    db.commit()
    return {"user_id": payload.user_id, "role": target.role, "level": row.level,
            "pro": True, "note": "一次性赞助，永久有效，不自动续费"}


@router.delete("/admin/sponsorships/{user_id}")
def revoke_sponsorship(
    user_id: int,
    admin: User = Depends(require_super),
    db: Session = Depends(get_db),
):
    """撤销赞助（仅超管；退款/违规）。置 revoked_at，立即失去赞助带来的 pro，记录保留。

    同样**不改 user.role**：如果这个 pro 是后台单独授予的，不会被赞助撤销连带降级。
    """
    row = db.query(Sponsorship).filter(Sponsorship.user_id == user_id).first()
    if row is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "无赞助记录"})
    if row.revoked_at is None:
        row.revoked_at = utcnow()
    target = db.get(User, user_id)
    db.add(AdminAuditLog(admin_user_id=admin.user_id, action="revoke_sponsorship",
                         target_table="sponsorship", target_id=str(row.vip_id),
                         detail_json=f'{{"user_id":{user_id}}}'))
    db.commit()
    return {"user_id": user_id, "role": target.role if target else None,
            "revoked": True, "pro": has_pro_access(target, db) if target else False}


@router.get("/admin/sponsorships")
def list_sponsorships(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.query(Sponsorship).all()
    return [
        {"user_id": r.user_id, "level": r.level, "source": r.source,
         "revoked": r.revoked_at is not None,
         "granted_at": r.create_time.isoformat() if r.create_time else None}
        for r in rows
    ]
