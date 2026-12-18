"""路由：招募券（13.5 落地）

自评审 P-36/P-37 修正：
- 过期券不再按「未用」计入（查询时过滤，并提供惰性置为 expired）；
- 核销必须校验目标 snapshot 属于当前用户，避免「用我的券核销别人的局」。
"""
import datetime
from timeutil import utcnow

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, text
from sqlalchemy.orm import Session

from database import get_db
from deps import require_login
from models import RecruitmentTicket, TicketStatus, Snapshot, User

router = APIRouter(prefix="/api/tickets", tags=["tickets"])


def _expire_stale(db: Session, user_id: int):
    """把已过期但仍为 unused 的券置为 expired（惰性清理，避免依赖定时任务）。"""
    now = utcnow()
    db.query(RecruitmentTicket).filter(
        RecruitmentTicket.user_id == user_id,
        RecruitmentTicket.status == TicketStatus.UNUSED,
        RecruitmentTicket.expire_time.isnot(None),
        RecruitmentTicket.expire_time < now,
    ).update({"status": TicketStatus.EXPIRED}, synchronize_session=False)
    db.commit()


@router.get("")
def list_tickets(user: User = Depends(require_login), db: Session = Depends(get_db)):
    """我的券（P-36：先惰性过期，再按状态统计）。"""
    _expire_stale(db, user.user_id)
    rows = db.query(RecruitmentTicket).filter(
        RecruitmentTicket.user_id == user.user_id).all()
    counts = {"unused": 0, "used": 0, "expired": 0}
    for r in rows:
        counts[r.status.value] = counts.get(r.status.value, 0) + 1
    return {"counts": counts,
            "items": [{"ticket_id": r.ticket_id, "status": r.status.value,
                       "campaign_id": r.campaign_id,
                       "expire_time": r.expire_time.isoformat() if r.expire_time else None}
                      for r in rows]}


@router.post("/{ticket_id}/use")
def use_ticket(
    ticket_id: int,
    snapshot_id: int,
    user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """核销券（条件更新 + 归属校验）。

    - 先校验 snapshot 属于当前用户（P-37）；
    - 再用「WHERE status='unused'」条件更新，影响行数为 0 即已被占用/过期。
    """
    snap = db.get(Snapshot, snapshot_id)
    if snap is None or snap.deleted_at is not None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "局面不存在"})
    if snap.user_id != user.user_id:
        raise HTTPException(403, detail={"code": "FORBIDDEN",
                                         "message": "只能用自己的券核销自己的局面"})

    _expire_stale(db, user.user_id)

    res = db.execute(text("""
        UPDATE recruitment_ticket
           SET status = 'used', used_snapshot_id = :snap
         WHERE ticket_id = :tid AND user_id = :uid AND status = 'unused'
    """), {"snap": snapshot_id, "tid": ticket_id, "uid": user.user_id})
    db.commit()
    if res.rowcount == 0:
        ticket = db.get(RecruitmentTicket, ticket_id)
        if ticket is None or ticket.user_id != user.user_id:
            raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "券不存在"})
        raise HTTPException(409, detail={"code": "TICKET_UNAVAILABLE",
                                         "message": f"该券当前状态为 {ticket.status.value}，不可使用"})
    return {"ticket_id": ticket_id, "used_snapshot_id": snapshot_id, "status": "used"}
