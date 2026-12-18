"""路由：用户管理（仅 admin）。

设计要点（为什么这么做，见每段注释）：
1. **禁用不等于删除**：禁用只改 is_active，登录被拒、旧令牌立即失效，数据全留着。
2. **删除有门槛**：只要该用户还有任何业务数据（局面/对局/图片/票据…），一律拒绝，
   并把各表条数返回给管理员看——避免「点一下就清空别人历史」的误操作。
3. **保护自己**：不能改自己的角色、不能禁用/删除自己，避免把自己锁在门外。
4. **保护系统**：任何会让「启用的管理员」变成 0 的操作都被拒绝。
5. **全部落审计**：每次写操作写 admin_audit_log，可追溯谁在什么时候改了谁。
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

import csv
import io
import secrets
import string
from datetime import timedelta

from timeutil import utcnow
from backup import snapshot, list_backups
from storage import remove_upload, hide_upload
from account_cleanup import purge_trashed_content, settle_account
from nicknames import clean_nickname, nickname_taken
from validators import require_password
from procode import create_codes

from database import get_db
from deps import require_admin, require_super, is_super, has_pro_access
from models import (
    User, AdminAuditLog, Snapshot, Run, Route, ImageAsset, PasswordResetRequest,
    RecognitionJob, Correction, Sponsorship, LoadoutPreset,
    RecruitmentTicket, SnapshotShare,
    Post, Comment, Friendship, Message, PostReport,
)
from security import hash_password, gen_temp_password

router = APIRouter(prefix="/api/admin/users", tags=["admin"])

ROLES = ("player", "pro", "admin")
# 对外的叫法统一在这里改：库里还是 player/pro/admin，界面说人话
ROLE_LABEL = {"player": "普通玩家", "pro": "VIP", "admin": "管理员"}

# 删除前的引用检查：模型 + 引用列 + 给人看的名字
REF_TABLES = [
    (Snapshot, "user_id", "局面"),
    (Run, "user_id", "对局"),
    (Route, "user_id", "路线"),
    (ImageAsset, "user_id", "截图"),
    (RecognitionJob, "user_id", "识别任务"),
    (Correction, "reviewer_id", "纠错审核"),
    (LoadoutPreset, "user_id", "预设"),
    (RecruitmentTicket, "user_id", "招募券"),
    (SnapshotShare, "from_user_id", "分享（发出）"),
    (SnapshotShare, "to_user_id", "分享（收到）"),
    # 社区/社交数据**不在这里拦**：它们随账号一起处理（见 _settle_account）。
    # 早先这里列了帖子/评论/好友/私聊，结果是「只要加过好友就永远删不掉号」，
    # 而用户根本没有「我的好友/我的评论」入口去清理 —— 死结。
]


class UserPatch(BaseModel):
    role: str | None = None
    is_active: int | None = Field(default=None, ge=0, le=1)


class ResetPasswordIn(BaseModel):
    password: str | None = Field(default=None, min_length=8, max_length=128)


def _ts(dt):
    """统一输出带时区的 ISO 时间，前端 new Date() 能直接按本地时区渲染。

    库里存的是 naive UTC，直接 toISOString 会被当成本地时间，差 8 小时。
    """
    if dt is None:
        return None
    return dt.isoformat() + "Z"


def _brief(u: User, sponsored: bool = False, sponsored_at=None, pro: bool | None = None) -> dict:
    if pro is None:
        pro = u.role in ("pro", "admin") or sponsored
    return {
        "user_id": u.user_id,
        "nickname": u.nickname,
        "role": u.role,
        "role_label": ROLE_LABEL.get(u.role, u.role),
        "pro": bool(pro),
        "is_super": 1 if is_super(u) else 0,
        "is_active": 1 if (u.is_active is None or int(u.is_active) == 1) else 0,
        "has_password": bool(u.password_hash),
        "token_version": u.token_version,
        # 赞赏记录：后台一眼看出这个人付过钱没有，避免重复收钱或误降级
        "sponsored": sponsored,
        "sponsored_at": sponsored_at,
        "create_time": _ts(u.create_time),
        "update_time": _ts(u.update_time),
        "last_login_at": _ts(u.last_login_at),
    }


def _audit(db: Session, admin: User, action: str, target_id, detail: str = None):
    db.add(AdminAuditLog(
        admin_user_id=admin.user_id,
        action=action,
        target_table="user",
        target_id=str(target_id),
        detail_json=detail,
    ))


def _active_admin_count(db: Session, exclude_id: int | None = None) -> int:
    q = db.query(User).filter(User.role == "admin",
                              or_(User.is_active.is_(None), User.is_active == 1))
    if exclude_id is not None:
        q = q.filter(User.user_id != exclude_id)
    return q.count()


def _active_super_count(db: Session, exclude_id: int | None = None) -> int:
    q = db.query(User).filter(User.is_super == 1,
                              User.role == "admin",
                              or_(User.is_active.is_(None), User.is_active == 1))
    if exclude_id is not None:
        q = q.filter(User.user_id != exclude_id)
    return q.count()


def _assert_can_manage(admin: User, target: User, new_role: str | None = None):
    """普通管理员只能管普通玩家 / VIP。

    碰管理员账号（改角色、重置口令、停用）或者想把谁提成管理员，
    一律要求超管。否则「A 提 B 当管理员、B 再把 A 删掉」这种循环无法收敛。
    """
    if is_super(admin):
        return
    if is_super(target) or target.role == "admin":
        raise HTTPException(403, detail={"code": "SUPER_REQUIRED",
                                        "message": "只有超级管理员能操作管理员账号"})
    if new_role == "admin":
        raise HTTPException(403, detail={"code": "SUPER_REQUIRED",
                                        "message": "只有超级管理员能任命管理员"})


def _get_user_or_404(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "用户不存在"})
    return user


def _gen_password(n: int = 10) -> str:
    """生成一次性口令：去掉容易看错的 0/O/1/l/I。"""
    alphabet = "".join(c for c in string.ascii_letters + string.digits if c not in "0O1lI")
    return "".join(secrets.choice(alphabet) for _ in range(n))


# ---------------------------------------------------------------- 概览
@router.get("/summary")
def summary(admin=Depends(require_admin), db: Session = Depends(get_db)):
    """页面顶部的四张小卡：总数 / 管理员 / 专业 / 已禁用。"""
    total = db.query(func.count(User.user_id)).scalar() or 0
    admins = db.query(func.count(User.user_id)).filter(User.role == "admin").scalar() or 0
    active_sp = db.query(Sponsorship.user_id).filter(Sponsorship.revoked_at.is_(None))
    pros = db.query(func.count(User.user_id)).filter(
        or_(User.role == "pro", User.user_id.in_(active_sp))).scalar() or 0
    disabled = db.query(func.count(User.user_id)).filter(User.is_active == 0).scalar() or 0
    return {"total": total, "admin": admins, "pro": pros, "disabled": disabled}


# ---------------------------------------------------------------- 列表
@router.get("")
def list_users(
    q: str = "",
    role: str = "",
    active: str = "",          # "" 全部 / "1" 启用 / "0" 禁用
    reg: str = "",             # "" 全部 / "7" / "30" / "90" 最近N天注册 / "old" 超过90天
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    admin=Depends(require_admin),
    db: Session = Depends(get_db),
):
    """列表 + 搜索 + 筛选 + 分页。昵称用包含匹配，大小写不敏感。"""
    query = db.query(User)
    if q.strip():
        query = query.filter(User.nickname.ilike(f"%{q.strip()}%"))
    if role == "pro":
        # 权益单源后赞助者 role 仍是 player，按「赞助玩家」筛选要按权益来源算
        active_sp = db.query(Sponsorship.user_id).filter(Sponsorship.revoked_at.is_(None))
        query = query.filter(or_(User.role == "pro", User.user_id.in_(active_sp)))
    elif role in ROLES:
        query = query.filter(User.role == role)
    if active == "1":
        query = query.filter(or_(User.is_active.is_(None), User.is_active == 1))
    elif active == "0":
        query = query.filter(User.is_active == 0)
    if reg in ("7", "30", "90"):
        query = query.filter(User.create_time >= utcnow() - timedelta(days=int(reg)))
    elif reg == "old":
        query = query.filter(User.create_time < utcnow() - timedelta(days=90))

    total = query.count()
    limit = max(1, min(limit, 200))
    rows = (query.order_by(User.user_id.asc())
                 .offset(max(0, offset)).limit(limit).all())
    # 一次性把本页用户的赞助记录查出来，别逐行查库
    ids = [u.user_id for u in rows]
    sp = {}
    if ids:
        for s in db.query(Sponsorship).filter(Sponsorship.user_id.in_(ids)).all():
            if s.revoked_at is None:
                sp[s.user_id] = s
    items = [_brief(u, sponsored=u.user_id in sp,
                    sponsored_at=_ts(sp[u.user_id].create_time) if u.user_id in sp else None,
                    pro=(u.role in ("pro", "admin") or u.user_id in sp))
             for u in rows]
    return {"total": total, "limit": limit, "offset": offset,
            "items": items, "me": admin.user_id}


# ---------------------------------------------------------------- 新建
class CreateUserIn(BaseModel):
    nickname: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=8, max_length=128)
    role: str = "player"


@router.post("", status_code=201)
def create_user(
    payload: CreateUserIn,
    admin=Depends(require_super),
    db: Session = Depends(get_db),
):
    """建号。注册接口一律 player，只有这里能直接给 admin/VIP。

    仅超管可用：普通管理员能建号的话，等于人人都能给自己拉一个管理员。
    """
    if payload.role not in ROLES:
        raise HTTPException(400, detail={"code": "BAD_ROLE",
                                        "message": f"角色只能是 {'/'.join(ROLES)}"})
    nick = clean_nickname(payload.nickname)
    pwd = require_password(payload.password)
    if nickname_taken(db, nick):
        raise HTTPException(409, detail={"code": "NICKNAME_TAKEN", "message": "昵称已存在"})
    user = User(
        nickname=nick,
        password_hash=hash_password(pwd),
        role=payload.role,
        is_active=1,
    )
    db.add(user)
    db.flush()
    _audit(db, admin, "create_user", user.user_id, f"role={payload.role}")
    db.commit()
    db.refresh(user)
    return _brief(user, pro=has_pro_access(user, db))


# ---------------------------------------------------------------- 赞助兑换码
class ProCodeIn(BaseModel):
    count: int = Field(default=1, ge=1, le=50)
    note: str | None = Field(default=None, max_length=128)


@router.post("/pro-codes", status_code=201)
def gen_pro_codes(payload: ProCodeIn, admin=Depends(require_super),
                  db: Session = Depends(get_db)):
    """生成一次性赞助码（一码一人）。明文只在这里返回，请当场复制发给对方。"""
    codes = create_codes(db, payload.count, payload.note)
    _audit(db, admin, "gen_pro_codes", "-", f"count={len(codes)},note={payload.note or ''}")
    db.commit()
    return {"codes": codes, "count": len(codes)}


@router.get("/pro-codes")
def list_pro_codes(limit: int = Query(50, ge=1, le=200),
                   admin=Depends(require_super), db: Session = Depends(get_db)):
    """看最近的码及使用情况（谁用的、什么时候）。"""
    from models import ProCode
    rows = db.query(ProCode).order_by(ProCode.code_id.desc()).limit(limit).all()
    names = {}
    ids = [r.used_by for r in rows if r.used_by]
    if ids:
        for u in db.query(User).filter(User.user_id.in_(ids)).all():
            names[u.user_id] = u.nickname
    return [{
        "code": r.code,
        "note": r.note,
        # used_by 有值但查不到昵称 = 使用者已注销。
        # 这时不能回落到 None，否则前端会显示「未使用」，把废码当新码发出去。
        "used_by": (names.get(r.used_by, "已注销用户") if r.used_by else None),
        "used_at": _ts(r.used_at),
        "create_time": _ts(r.create_time),
    } for r in rows]


@router.delete("/pro-codes/{code}")
def revoke_pro_code(code: str, admin=Depends(require_super),
                    db: Session = Depends(get_db)):
    """作废一个**还没被用**的赞助码。

    已经兑换过的不给删：那条记录是「谁在什么时候用了哪个码」的唯一凭证，
    删掉就查不出赞助来源了。要收回权限请撤销赞赏（DELETE /api/admin/users/{id}/sponsorship）。
    """
    from models import ProCode
    row = db.query(ProCode).filter(ProCode.code == code.strip().upper()).first()
    if row is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "没有这个码"})
    if row.used_by is not None:
        raise HTTPException(409, detail={"code": "CODE_USED",
                                        "message": "这个码已经被使用，不能作废"})
    db.delete(row)
    _audit(db, admin, "revoke_pro_code", "-", f"code={row.code}")
    db.commit()
    return {"revoked": True, "code": row.code}


# ---------------------------------------------------------------- 导出
def _csv_safe(v) -> str:
    """防 CSV 公式注入：以 = + - @ 开头的单元格前置单引号。

    Excel/WPS 会把这类开头当成公式执行（`=1+1`、`=cmd|...`），
    昵称是用户可控的，导出时必须在源头挡掉。
    """
    s = "" if v is None else str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@") else s


@router.get("/export.csv")
def export_csv(admin=Depends(require_super), db: Session = Depends(get_db)):
    """导出全部用户清单。utf-8-sig 是为了 Excel 打开不乱码。"""
    rows = db.query(User).order_by(User.user_id.asc()).all()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["user_id", "昵称", "角色", "状态", "注册时间(UTC)", "最后登录(UTC)"])
    for u in rows:
        w.writerow([
            u.user_id, _csv_safe(u.nickname), ROLE_LABEL.get(u.role, u.role),
            "启用" if (u.is_active is None or int(u.is_active) == 1) else "已禁用",
            u.create_time.strftime("%Y-%m-%d %H:%M") if u.create_time else "",
            u.last_login_at.strftime("%Y-%m-%d %H:%M") if u.last_login_at else "从未登录",
        ])
    return Response(
        content=buf.getvalue().encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="blackflow-users.csv"'},
    )


# ---------------------------------------------------------------- 操作记录
ACTION_LABEL = {
    "create_user": "新建用户",
    "patch_user": "修改角色/状态",
    "reset_password": "重置口令",
    "delete_user": "删除用户",
    "revoke_tokens": "强制下线",
}


@router.get("/audit")
def audit_log(limit: int = Query(50, ge=1, le=500),
              admin=Depends(require_super), db: Session = Depends(get_db)):
    """最近的管理操作。谁、什么时候、对谁做了什么。"""
    limit = max(1, min(limit, 200))
    rows = (db.query(AdminAuditLog, User.nickname)
              .outerjoin(User, AdminAuditLog.admin_user_id == User.user_id)
              .order_by(AdminAuditLog.log_id.desc())
              .limit(limit).all())
    return [{
        "log_id": log.log_id,
        "admin": nick or "（已删除账号）",
        "action": log.action,
        "action_label": ACTION_LABEL.get(log.action, log.action),
        "target_id": log.target_id,
        "detail": log.detail_json,
        "time": _ts(log.create_time),
    } for log, nick in rows]


# ---------------------------------------------------------------- 删除前快照
@router.get("/backups")
def backups(admin=Depends(require_super)):
    """列出删除前自动生成的数据快照（最近的在前）。

    每次删用户 / 删帖 / 批量清理之前，系统会自动把整个库复制一份到
    <数据目录>/backups/。这里只给文件名和大小，绝对路径不外露。
    """
    items = list_backups(limit=30)
    return {
        "items": items,
        "total": len(items),
        "note": "恢复方式：停容器 → 用快照文件覆盖 blackflow.db → 启动。"
                "会把整个库回退到那一刻，之后的新数据会丢，属于最后手段。",
    }


@router.post("/backups", status_code=201)
def make_backup(admin=Depends(require_super)):
    """手动打一份快照。演示、演示前改数据、批量操作前都可以先点一下。"""
    name = snapshot("manual")
    if not name:
        raise HTTPException(500, detail={"code": "BACKUP_FAILED", "message": "快照失败，看后端日志"})
    return {"created": True, "name": name}


# ---------------------------------------------------------------- 长期未登录
def _stale_rows(db: Session, days: int):
    """超过 days 天没登录的普通账号。

    口径：以 last_login_at 为准；**从未登录过**的，用注册时间起算
    （否则新注册但从没登录的号会永远不算「不活跃」，清理就失去意义）。
    管理员一律排除——清理脚本不该碰能管理系统的人。
    """
    cutoff = utcnow() - timedelta(days=days)
    return (db.query(User)
              .filter(User.role != "admin")
              .filter(or_(User.last_login_at < cutoff,
                          and_(User.last_login_at.is_(None), User.create_time < cutoff)))
              .order_by(User.user_id.asc())
              .all())


def _refs_of(db: Session, user_id: int, include_trashed: bool = True) -> dict:
    """业务数据计数。

    include_trashed=False 时，带 deleted_at 的表只看「在架」数据。
    删号流程需要这个区分：在架的一条都不能有；回收站里的可以随账号清掉，
    否则用户会遇到「帖子我都删了，为什么还说有数据不让删号」。
    """
    refs = {}
    for model, col, label in REF_TABLES:
        q = db.query(func.count()).select_from(model).filter(getattr(model, col) == user_id)
        if not include_trashed and hasattr(model, "deleted_at"):
            q = q.filter(model.deleted_at.is_(None))
        n = q.scalar()
        if n:
            refs[label] = n
    return refs


@router.get("/stale")
def stale_users(
    days: int = 30,
    admin=Depends(require_admin),
    db: Session = Depends(get_db),
):
    """预览：哪些账号超过 N 天没登录、能不能删。只读，不动数据。"""
    days = max(1, min(days, 3650))
    rows = _stale_rows(db, days)
    items = []
    for u in rows:
        refs = _refs_of(db, u.user_id)
        items.append({**_brief(u, pro=has_pro_access(u, db)), "refs": refs,
                      "deletable": not refs,
                      "reason": "" if not refs else f"有 {sum(refs.values())} 条业务数据"})
    return {
        "days": days,
        "cutoff": _ts(utcnow() - timedelta(days=days)),
        "total": len(items),
        "deletable": sum(1 for i in items if i["deletable"]),
        "items": items,
    }


class PurgeIn(BaseModel):
    days: int = Field(30, ge=1, le=3650)
    user_ids: list[int] | None = None      # 只清理勾选的；不传 = 全部符合条件
    dry_run: bool = True
    confirm: str = ""                       # 必须等于 DELETE 才真删


@router.post("/purge-inactive")
def purge_inactive(
    payload: PurgeIn,
    admin=Depends(require_super),
    db: Session = Depends(get_db),
):
    """清理长期未登录账号。

    两步走（dry_run 默认 true）：先看预览，再带 confirm=DELETE 才真删。
    只删「名下没有任何业务数据」的账号，有数据的跳过并在响应里列出来。
    """
    rows = _stale_rows(db, payload.days)
    if payload.user_ids:
        wanted = set(payload.user_ids)
        rows = [u for u in rows if u.user_id in wanted]

    planned, skipped = [], []
    for u in rows:
        refs = _refs_of(db, u.user_id)
        if refs:
            skipped.append({"user_id": u.user_id, "nickname": u.nickname,
                            "reason": f"有 {sum(refs.values())} 条业务数据", "refs": refs})
        else:
            planned.append({"user_id": u.user_id, "nickname": u.nickname,
                            "last_login_at": _ts(u.last_login_at),
                            "create_time": _ts(u.create_time)})

    dry = payload.dry_run or payload.confirm != "DELETE"
    if dry:
        return {"dry_run": True, "days": payload.days,
                "would_delete": planned, "skipped": skipped,
                "note": "这是预览，未删除任何数据；确认时传 confirm=DELETE"}

    # 真删之前先留一份快照：批量清理最容易一次带走好几个账号
    snap = snapshot("before-purge-users")

    for item in planned:
        uid = item["user_id"]
        # 审计记录保留，只断开外键指向
        db.query(AdminAuditLog).filter(AdminAuditLog.admin_user_id == uid) \
            .update({"admin_user_id": None})
        u = db.get(User, uid)
        if u is not None:
            db.delete(u)
    if planned:
        _audit(db, admin, "purge_inactive", "-",
               f"days={payload.days},deleted={len(planned)},snapshot={snap or '无'}")
    db.commit()
    return {"dry_run": False, "deleted": len(planned),
            "deleted_users": planned, "skipped": skipped, "snapshot": snap}


# ---------------------------------------------------------------- 批量操作
class BatchIn(BaseModel):
    user_ids: list[int] = Field(..., min_length=1, max_length=200)
    action: str                      # role / active / delete
    role: str | None = None
    is_active: int | None = Field(default=None, ge=0, le=1)


@router.post("/batch")
def batch(
    payload: BatchIn,
    admin=Depends(require_admin),
    db: Session = Depends(get_db),
):
    """批量改角色 / 启停 / 删除。逐条校验，单条失败不影响其他条。"""
    ok, failed = [], []
    batch_imgs: list[str] = []      # 循环里收集，commit 之后再删文件
    if payload.action == "delete" and not is_super(admin):
        raise HTTPException(403, detail={"code": "SUPER_REQUIRED",
                                        "message": "只有超级管理员能删除账号"})
    # 批量删除前留快照：一次能带走多个账号，比单删更需要回退点
    snap = snapshot("before-batch-delete-users") if payload.action == "delete" else None
    for uid in payload.user_ids:
        user = db.get(User, uid)
        if user is None:
            failed.append({"user_id": uid, "reason": "用户不存在"})
            continue
        try:
            if payload.action == "delete":
                if user.user_id == admin.user_id:
                    raise HTTPException(400, detail={"code": "SELF_DELETE", "message": "不能删除自己"})
                if is_super(user):
                    raise HTTPException(400, detail={"code": "SUPER_LOCKED",
                                                    "message": "超级管理员不能删除"})
                if user.role == "admin" and _active_admin_count(db, exclude_id=uid) == 0:
                    raise HTTPException(409, detail={"code": "LAST_ADMIN",
                                                    "message": "系统至少要保留一个启用的管理员"})
                refs = _refs_of(db, uid, include_trashed=False)
                if refs:
                    raise HTTPException(409, detail={"code": "USER_HAS_DATA",
                                                    "message": f"有 {sum(refs.values())} 条未删除的数据"})
                batch_imgs += purge_trashed_content(db, uid)
                batch_imgs += settle_account(db, uid)
                db.query(AdminAuditLog).filter(AdminAuditLog.admin_user_id == uid) \
                    .update({"admin_user_id": None})
                nickname = user.nickname
                _audit(db, admin, "delete_user", uid, f"batch,nickname={nickname}")
                db.delete(user)
                ok.append({"user_id": uid, "nickname": nickname})
            else:
                changes = _apply_changes(
                    db, admin, user,
                    role=payload.role if payload.action == "role" else None,
                    is_active=payload.is_active if payload.action == "active" else None,
                    audit_action="batch_" + payload.action,
                )
                ok.append({"user_id": uid, "nickname": user.nickname,
                           "changes": changes})
        except HTTPException as e:
            d = e.detail if isinstance(e.detail, dict) else {"message": str(e.detail)}
            failed.append({"user_id": uid, "nickname": user.nickname,
                           "reason": d.get("message") or d.get("code")})
    db.commit()
    # 事务成功后再删图：回滚了图片却已经没了，是最难查的一类脏数据
    for path in batch_imgs:
        remove_upload(path)
    return {"ok": ok, "failed": failed, "ok_count": len(ok), "failed_count": len(failed),
            "snapshot": snap}


# ---------------------------------------------------------------- 详情
# ---------------------------------------------------------------- 密码重置申请
class PwdReqHandleIn(BaseModel):
    action: str = Field(pattern="^(reset|ignore)$")
    note: str | None = Field(default=None, max_length=128)


def _pwd_req_brief(r: PasswordResetRequest, user: User | None) -> dict:
    return {
        "request_id": r.request_id,
        "nickname": r.nickname,
        "user_id": r.user_id,
        "exists": bool(user),
        "role": user.role if user else None,
        "is_active": (1 if (user.is_active is None or int(user.is_active) == 1) else 0) if user else 0,
        "contact": r.contact,
        "note": r.note,
        "status": r.status,
        "create_time": _ts(r.create_time),
        "handled_at": _ts(r.handled_at),
    }


@router.get("/password-requests")
def list_password_requests(status: str = "pending", limit: int = 50,
                           admin=Depends(require_admin),
                           db: Session = Depends(get_db)):
    """管理端待办：谁在登录页点了「忘记密码」。

    默认只回 pending。列表里带 `exists`：昵称对不上账号时也能看到（用户可能打错），
    管理员据此判断是「这人记错名」还是「确实有这个号」。
    """
    limit = max(1, min(limit, 200))
    q = db.query(PasswordResetRequest)
    if status in ("pending", "done", "ignored"):
        q = q.filter(PasswordResetRequest.status == status)
    rows = q.order_by(PasswordResetRequest.create_time.desc()).limit(limit).all()

    uids = [r.user_id for r in rows if r.user_id]
    users = {}
    if uids:
        users = {u.user_id: u for u in db.query(User).filter(User.user_id.in_(uids)).all()}

    return {
        "total": db.query(PasswordResetRequest)
                  .filter(PasswordResetRequest.status == "pending").count(),
        "items": [_pwd_req_brief(r, users.get(r.user_id)) for r in rows],
    }


@router.post("/password-requests/{request_id}/handle")
def handle_password_request(request_id: int, payload: PwdReqHandleIn,
                            admin=Depends(require_super),
                            db: Session = Depends(get_db)):
    """处理一条重置申请：重置密码，或忽略。

    reset 会顺手做三件事：
    - 生成一次性临时密码（10 位、字母数字混排，满足注册强度规则）
    - `token_version + 1`：对方所有已登录的会话立即失效，不会出现「密码改了旧设备还开着」
    - 明文密码**只在这次响应里返回一次**，不落库、不写审计，由管理员私信给本人
    """
    req = db.query(PasswordResetRequest).filter(
        PasswordResetRequest.request_id == request_id).first()
    if req is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "这条申请不存在"})
    if req.status != "pending":
        raise HTTPException(409, detail={"code": "ALREADY_HANDLED",
                                        "message": "这条申请已经处理过了"})

    temp = None
    if payload.action == "reset":
        user = (db.query(User).filter(User.user_id == req.user_id).first()
                if req.user_id else None)
        if user is None:
            from routes.auth import _find_user
            user = _find_user(db, req.nickname)
        if user is None:
            raise HTTPException(404, detail={"code": "NO_USER",
                                            "message": "这个昵称没有对应账号，可能填错了"})
        temp = gen_temp_password()
        user.password_hash = hash_password(temp)
        user.token_version = (user.token_version or 0) + 1
        user.update_time = utcnow()
        req.user_id = user.user_id
        req.status = "done"
    else:
        req.status = "ignored"

    req.handled_by = admin.user_id
    req.handled_at = utcnow()
    _audit(db, admin, f"pwd_reset_{payload.action}", req.user_id or 0,
           f"req#{request_id} {req.nickname}")
    db.commit()

    return {
        "ok": True,
        "request_id": request_id,
        "nickname": req.nickname,
        "status": req.status,
        "temp_password": temp,        # 只在 reset 时有值，且只返回这一次
    }


@router.get("/{user_id}")
def get_user(user_id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    """单个用户 + 名下数据条数。删除前想知道「他到底有没有数据」，看这个。"""
    user = _get_user_or_404(db, user_id)
    refs = {}
    for model, col, label in REF_TABLES:
        n = db.query(func.count()).select_from(model).filter(getattr(model, col) == user_id).scalar()
        if n:
            refs[label] = n
    return {**_brief(user, pro=has_pro_access(user, db)), "refs": refs,
            "total_refs": sum(refs.values())}


# ---------------------------------------------------------------- 改角色 / 启停
def _apply_changes(db, admin, user, role=None, is_active=None, audit_action="patch_user"):
    """守卫 + 变更 + 落审计（**不提交**）。单个与批量共用，避免两套规则漂移。"""
    _assert_can_manage(admin, user, role)

    # 超级管理员有且只有一个：既不能再提一个，也不能把现有的降级/停用
    if is_super(user) and (role not in (None, "admin")
                           or (is_active is not None and int(is_active) == 0)):
        raise HTTPException(400, detail={"code": "SUPER_LOCKED",
                                        "message": "超级管理员有且只有一个，不能降级或停用"})

    if role is not None:
        if role not in ROLES:
            raise HTTPException(400, detail={"code": "BAD_ROLE",
                                            "message": f"角色只能是 {'/'.join(ROLES)}"})
        if user.user_id == admin.user_id:
            # 自己给自己降级 = 可能再也没人管得了这个系统
            raise HTTPException(400, detail={"code": "SELF_ROLE", "message": "不能修改自己的角色"})
        if user.role == "admin" and role != "admin" \
                and _active_admin_count(db, exclude_id=user.user_id) == 0:
            raise HTTPException(409, detail={"code": "LAST_ADMIN",
                                            "message": "系统至少要保留一个启用的管理员"})
        # 超管降级后系统就没人能管管理员了，除非还有另一个超管
        if is_super(user) and role != "admin" \
                and _active_super_count(db, exclude_id=user.user_id) == 0:
            raise HTTPException(409, detail={"code": "LAST_SUPER",
                                            "message": "系统至少要保留一个超级管理员"})

    if is_active is not None:
        if user.user_id == admin.user_id:
            raise HTTPException(400, detail={"code": "SELF_DISABLE", "message": "不能禁用自己"})
        if int(is_active) == 0 and user.role == "admin" \
                and _active_admin_count(db, exclude_id=user.user_id) == 0:
            raise HTTPException(409, detail={"code": "LAST_ADMIN",
                                            "message": "系统至少要保留一个启用的管理员"})
        if int(is_active) == 0 and is_super(user) \
                and _active_super_count(db, exclude_id=user.user_id) == 0:
            raise HTTPException(409, detail={"code": "LAST_SUPER",
                                            "message": "系统至少要保留一个超级管理员"})

    changes = []
    if role is not None and role != user.role:
        changes.append(f"role:{user.role}->{role}")
        user.role = role
    if is_active is not None and int(is_active) != int(user.is_active or 0):
        changes.append(f"active:{int(user.is_active or 0)}->{int(is_active)}")
        user.is_active = int(is_active)

    if changes:
        # 只有「禁用」才吊销令牌，用来彻底断掉一个可能已被盗的会话。
        #
        # 改角色**不需要**吊销：令牌里只有 uid 和版本号、没有角色，
        # require_admin 每次都按 uid 查库拿最新 role —— 降级当场就是 403。
        # 早先这里不分青红皂白 +1，后果是把人提成管理员、或给人解禁，
        # 对方正在浏览的页面会突然全部 401、被弹回登录页，还不知道发生了什么。
        if is_active is not None and int(is_active) == 0:
            user.token_version = (user.token_version or 0) + 1
        _audit(db, admin, audit_action, user.user_id, ",".join(changes))
    return changes


@router.patch("/{user_id}")
def patch_user(
    user_id: int,
    payload: UserPatch,
    admin=Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = _get_user_or_404(db, user_id)
    if payload.role is None and payload.is_active is None:
        raise HTTPException(400, detail={"code": "EMPTY_PATCH", "message": "没有要修改的内容"})

    changes = _apply_changes(db, admin, user, payload.role, payload.is_active)
    if not changes:
        return {**_brief(user, pro=has_pro_access(user, db)), "changed": False}
    db.commit()
    db.refresh(user)
    return {**_brief(user, pro=has_pro_access(user, db)), "changed": True, "changes": changes}


# ---------------------------------------------------------------- 重置口令
@router.post("/{user_id}/reset-password")
def reset_password(
    user_id: int,
    payload: ResetPasswordIn,
    admin=Depends(require_admin),
    db: Session = Depends(get_db),
):
    """重置口令。不传 password 就随机生成，明文只在这次响应里返回一次。

    普通管理员只能重置玩家/VIP 的口令，动管理员要超管。
    """
    user = _get_user_or_404(db, user_id)
    _assert_can_manage(admin, user)
    pwd = require_password(payload.password) if payload.password else _gen_password(10)
    user.password_hash = hash_password(pwd)
    user.token_version = (user.token_version or 0) + 1   # 踢掉所有已登录会话
    _audit(db, admin, "reset_password", user.user_id, "generated" if not payload.password else "manual")
    db.commit()
    return {"user_id": user.user_id, "nickname": user.nickname,
            "password": pwd, "generated": not bool(payload.password)}


# ---------------------------------------------------------------- 删除
@router.delete("/{user_id}")
def delete_user(user_id: int, admin=Depends(require_super), db: Session = Depends(get_db)):
    """删除用户。有业务数据就拒绝，并把条数返回，避免误删。"""
    user = _get_user_or_404(db, user_id)

    if user.user_id == admin.user_id:
        raise HTTPException(400, detail={"code": "SELF_DELETE", "message": "不能删除自己"})
    if is_super(user):
        raise HTTPException(400, detail={"code": "SUPER_LOCKED",
                                        "message": "超级管理员有且只有一个，不能删除"})
    if user.role == "admin" and _active_admin_count(db, exclude_id=user.user_id) == 0:
        raise HTTPException(409, detail={"code": "LAST_ADMIN",
                                        "message": "系统至少要保留一个启用的管理员"})

    # 只拦「还在架」的数据；回收站里的随账号一起清掉，不挡删号
    refs = _refs_of(db, user_id, include_trashed=False)
    if refs:
        total = sum(refs.values())
        raise HTTPException(409, detail={
            "code": "USER_HAS_DATA",
            "message": f"该用户还有 {total} 条未删除的数据，不能删除；如需停用请改为「禁用」",
            "refs": refs,
        })

    trashed_imgs = purge_trashed_content(db, user_id)       # 回收站里的：物理删
    settled_imgs = settle_account(db, user_id)             # 在架内容：物理删 + 清社交

    # 审计记录本身保留，但断开外键指向（admin_user_id 允许为空）
    db.query(AdminAuditLog).filter(AdminAuditLog.admin_user_id == user_id) \
        .update({"admin_user_id": None})

    nickname = user.nickname
    snap = snapshot("before-delete-user")     # 删之前留一份可回退的完整库
    _audit(db, admin, "delete_user", user_id,
           f"nickname={nickname},snapshot={snap or '无'},"
           f"trashed_posts={len(trashed_imgs)},settled={len(settled_imgs)}")
    db.delete(user)
    db.commit()
    # 记录都删了，图片没有保留意义（快照里仍有库，但图片文件本身不在快照里）
    for path in list(trashed_imgs) + list(settled_imgs):
        remove_upload(path)
    return {"deleted": True, "user_id": user_id, "nickname": nickname,
            "snapshot": snap, "purged_trashed": len(trashed_imgs),
            "settled_posts": len(settled_imgs)}


# ---------------------------------------------------------------- 赞赏（扫码付款）
class SponsorIn(BaseModel):
    note: str | None = Field(default=None, max_length=128)


@router.post("/{user_id}/sponsorship")
def mark_sponsored(user_id: int, payload: SponsorIn | None = None,
                   admin=Depends(require_super), db: Session = Depends(get_db)):
    """把某人标记为「已赞赏」并升到 VIP。

    sponsorship 表既是后台的赞赏凭证（列表显示已赞赏 + 时间），也是 pro 权益来源；
    v3.5 起不再改写 user.role，权限统一由 has_pro_access 判定。

    只有超管能做：涉及付费权益，普通管理员不该能随便给自己人开通。
    """
    user = _get_user_or_404(db, user_id)
    if user.role == "admin" or is_super(user):
        raise HTTPException(400, detail={"code": "IS_ADMIN",
                                        "message": "管理员账号不需要标记赞赏"})

    sp = db.query(Sponsorship).filter(Sponsorship.user_id == user_id).first()
    if sp is None:
        sp = Sponsorship(user_id=user_id, source="sponsorship", level=1, points=0)
        db.add(sp)
    else:
        # 之前撤销过（退款/误操作）的，重新开通；时间更新为这次
        sp.revoked_at = None
        sp.source = "sponsorship"
        sp.create_time = utcnow()

    # v3.5 单一口径：赞助只写 sponsorship，不改 user.role（前端看 /auth/me 的 pro）
    _audit(db, admin, "sponsor_grant", user_id, (payload.note if payload else "") or "")
    db.commit()
    return {"user_id": user_id, "nickname": user.nickname, "role": user.role,
            "pro": has_pro_access(user, db), "sponsored": True,
            "sponsored_at": _ts(sp.create_time)}


@router.delete("/{user_id}/sponsorship")
def revoke_sponsored(user_id: int,
                     admin=Depends(require_super), db: Session = Depends(get_db)):
    """撤销赞赏（退款或记错人）：标记撤销并把角色降回玩家。

    只降 pro，不碰 admin —— 管理员不会因为撤销赞赏被降级。
    """
    user = _get_user_or_404(db, user_id)
    sp = db.query(Sponsorship).filter(Sponsorship.user_id == user_id).first()
    if sp is None or sp.revoked_at is not None:
        raise HTTPException(404, detail={"code": "NO_SPONSORSHIP",
                                        "message": "这个人没有生效中的赞赏记录"})

    sp.revoked_at = utcnow()
    _audit(db, admin, "sponsor_revoke", user_id, "")
    db.commit()
    return {"user_id": user_id, "nickname": user.nickname, "role": user.role,
            "pro": has_pro_access(user, db), "sponsored": False}


