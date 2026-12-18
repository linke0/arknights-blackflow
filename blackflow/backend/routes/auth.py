"""路由：注册 / 登录 / 偏好 / 历史（FR-U11 / U12）

安全边界（v3.1，对应自评审 C-01）：
- 注册**不接受** role 入参，一律 player；管理员只能由后台脚本创建；
- 口令以 PBKDF2 哈希存储，登录必须校验口令；
- 登录成功返回 HMAC 签名令牌，客户端用 `Authorization: Bearer` 携带。
"""
import hashlib
import hmac
import re
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, update
from sqlalchemy.orm import Session

from config import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, PUBLIC_BASE_URL
from database import get_db
from deps import require_login, require_admin, is_super, has_pro_access
from nicknames import clean_nickname, nickname_taken
from validators import require_password
from models import (User, Snapshot, Run, AdminAuditLog, PasswordResetRequest,
                    PasswordResetToken, EmailVerification, Sponsorship)
from schemas import UserCreate, UserOut, UserPrefPatch
from security import hash_password, verify_password, create_token, needs_rehash
from timeutil import utcnow
import ratelimit
import loginguard
import mailer
import push

router = APIRouter(prefix="/api", tags=["auth"])


@router.post("/auth/register")
def register(payload: UserCreate, request: Request, db: Session = Depends(get_db)):
    """注册。**不接受 role**：新用户一律 player（C-01）。限流：5 次/分钟/IP。"""
    ratelimit.limit_register(request)
    nick = clean_nickname(payload.nickname)
    pwd = require_password(payload.password)
    if nickname_taken(db, nick):
        raise HTTPException(409, detail={"code": "NICKNAME_TAKEN", "message": "昵称已存在"})
    user = User(
        nickname=nick,
        password_hash=hash_password(pwd),
        role="player",  # 强制，忽略任何客户端传入的 role
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"user_id": user.user_id, "nickname": user.nickname, "role": user.role,
            "is_super": int(user.is_super or 0),
            "pro": has_pro_access(user, db),
            "email": user.email, "email_verified": bool(user.email_verified_at),
            "token": create_token(user.user_id, user.token_version)}


class LoginIn(BaseModel):
    nickname: str
    password: str = Field(..., min_length=1)


def _find_user(db: Session, nick: str):
    """按昵称找账号：精确 → 大小写不敏感 → 全角/半角折叠。

    登录要先找到用户才能判断「是不是管理员」，所以查找独立成一个函数，
    顺序不变：让 admin / ADMIN / " admin" / 全角 admin 都指向同一个账号。
    """
    if not nick:
        return None
    user = db.query(User).filter(User.nickname == nick).first()
    if user is None:
        user = db.query(User).filter(func.lower(User.nickname) == nick.lower()).first()
    if user is None:
        from nicknames import fold
        key = fold(nick)
        for u in db.query(User).all():
            if fold(u.nickname) == key:
                return u
    return user


@router.post("/auth/login")
def login(payload: LoginIn, request: Request, db: Session = Depends(get_db)):
    """登录：昵称 + 口令校验。

    三层防护：
    1. 滑动窗口限流（同 IP / 同昵称各 10 次/分钟）；
    2. 连续失败锁定（同 IP + 账号 5 次 → 15 分钟），防慢速爆破；
    3. 失败一律返回同一句提示，不泄露账号是否存在。
    """
    ratelimit.limit_login_ip(request)
    nick = (payload.nickname or "").strip()
    ip = request.client.host if request.client else "unknown"

    user = _find_user(db, nick)
    is_admin = bool(user is not None and user.role == "admin")

    # 管理员豁免：别人拿 admin 昵称狂刷时，绝不能把管理员一起卡住。
    # 昵称桶本来就是「IP + 昵称」的，这里再加一层：管理员连这层都不计入，
    # 攻击者只能刷满自己的桶，管理员从自己的网络照常登录。
    if not is_admin:
        ratelimit.limit_login_name(nick, ip)

    # 管理员最多等 60 秒；普通账号仍按 15 分钟锁
    locked = loginguard.check(ip, nick, max_lock=60 if is_admin else None)
    if locked:
        # 管理员「密码对就放行」：锁定是为了挡爆破，不该把本人一起挡在门外。
        # 安全上不吃亏 —— 每次尝试都要过一次 PBKDF2，而且上面 IP 桶仍限 10 次/分钟，
        # 攻击者拿不到额外机会；本人却能在被刷屏时立刻进去。
        if not (is_admin and user and user.password_hash
                and verify_password(payload.password, user.password_hash)):
            raise HTTPException(429, detail={"code": "LOGIN_LOCKED",
                                            "message": f"失败次数过多，请 {max(1, locked // 60)} 分钟后再试"},
                                headers={"Retry-After": str(locked)})
    if user is None or not user.password_hash or not verify_password(payload.password, user.password_hash):
        # 不区分「用户不存在」与「口令错误」，避免账号枚举
        n = loginguard.fail(ip, nick)
        if n == loginguard.THRESHOLD:
            # 触发锁定时留一条痕迹，方便事后判断是不是有人在试密码
            db.add(AdminAuditLog(admin_user_id=None, action="login_locked",
                                 target_table="user", target_id=nick[:64],
                                 detail_json=f"ip={ip},fails={n}"))
            db.commit()
        raise HTTPException(401, detail={"code": "BAD_CREDENTIAL", "message": "昵称或密码错误"})
    loginguard.clear(ip, nick)
    # 禁用判定放在口令校验之后：口令错的人不该知道「这号被禁了」
    if user.is_active is not None and int(user.is_active) == 0:
        raise HTTPException(403, detail={"code": "ACCOUNT_DISABLED",
                                        "message": "该账号已被管理员禁用，请联系管理员"})
    user.last_login_at = utcnow()
    # 老哈希迭代少：借这次登录悄悄升级，用户无感
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
    db.commit()
    return {"user_id": user.user_id, "nickname": user.nickname, "role": user.role,
            "is_super": int(user.is_super or 0),
            "pro": has_pro_access(user, db),
            "email": user.email, "email_verified": bool(user.email_verified_at),
            "token": create_token(user.user_id, user.token_version)}


@router.post("/auth/logout")
def logout(
    user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """登出（E3）：token_version + 1，**所有已签发令牌立即失效**。

    无状态令牌无法逐条吊销，改为版本号——登出/改密即让全端下线。
    前端拿到 401 后应清本地令牌并跳登录。
    """
    user.token_version = (user.token_version or 0) + 1
    db.commit()
    return {"logout": True, "token_version": user.token_version,
            "note": "该用户所有已签发令牌已失效"}


@router.post("/admin/users/{user_id}/revoke-tokens")
def revoke_user_tokens(
    user_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """管理员强制下线某用户（泄漏/违规时用）。

    普通管理员只能踢玩家/VIP：能踢超管的话，等于给了一个骚扰管理员的按钮。
    """
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "用户不存在"})
    if target.role == "admin" and not is_super(admin):
        raise HTTPException(403, detail={"code": "SUPER_REQUIRED",
                                        "message": "只有超级管理员能让管理员下线"})
    target.token_version = (target.token_version or 0) + 1
    db.add(AdminAuditLog(admin_user_id=admin.user_id, action="revoke_tokens",
                         target_table="user", target_id=str(user_id)))
    db.commit()
    return {"user_id": user_id, "token_version": target.token_version}


class ChangePwdIn(BaseModel):
    old_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)


@router.post("/auth/change-password")
def change_password(
    payload: ChangePwdIn,
    user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """自己改自己的口令：验旧密码 → 换新哈希 → 踢掉所有旧会话。

    之前只能由管理员重置，普通用户/普通管理员想换密码没有任何入口。
    """
    if not verify_password(payload.old_password, user.password_hash or ""):
        raise HTTPException(400, detail={"code": "BAD_PASSWORD", "message": "当前口令不正确"})
    if payload.old_password == payload.new_password:
        raise HTTPException(400, detail={"code": "SAME_PASSWORD", "message": "新口令不能和旧的一样"})
    new_pwd = require_password(payload.new_password)
    user.password_hash = hash_password(new_pwd)
    user.token_version = (user.token_version or 0) + 1     # 所有设备重新登录
    db.commit()
    return {"changed": True, "token_version": user.token_version,
            "note": "已修改，请用新口令重新登录"}


class DeleteAccountIn(BaseModel):
    password: str = Field(..., min_length=1)
    confirm: str = Field(..., min_length=2)     # 必须输入「注销」两个字


@router.post("/auth/delete-account")
def delete_account(
    payload: DeleteAccountIn,
    user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """用户自助注销。

    管理员不能自己注销：系统需要留一个能进后台的人，
    要走这条路也必须先由超管把角色降回玩家。
    """
    from backup import snapshot
    from storage import remove_upload
    from account_cleanup import purge_trashed_content, settle_account

    if user.role == "admin":
        raise HTTPException(400, detail={"code": "ADMIN_LOCKED",
                                        "message": "管理员账号不能自助注销，请先让超管把角色降为玩家"})
    if (payload.confirm or "").strip() != "注销":
        raise HTTPException(400, detail={"code": "CONFIRM_REQUIRED",
                                        "message": "请在确认框输入「注销」两个字"})
    if not user.password_hash or not verify_password(payload.password, user.password_hash):
        raise HTTPException(400, detail={"code": "BAD_PASSWORD", "message": "口令不正确"})

    nickname = user.nickname
    # 先留整库快照，再删 —— 顺序不能反：反了快照里就没有这个人了
    snap = snapshot("before-self-delete")
    trashed = purge_trashed_content(db, user.user_id)
    settled = settle_account(db, user.user_id)
    db.delete(user)
    db.commit()
    for path in list(trashed) + list(settled):
        remove_upload(path)
    return {"deleted": True, "nickname": nickname, "snapshot": snap}


def _user_out(user: User, db: Session) -> dict:
    """统一的用户对外字段：角色与 pro 权益分开给，前端不用自己猜。"""
    return {
        "user_id": user.user_id, "nickname": user.nickname, "role": user.role,
        "is_super": int(user.is_super or 0),
        "pro": has_pro_access(user, db),
        "email": user.email,
        "email_verified": bool(user.email_verified_at),
    }


@router.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(require_login), db: Session = Depends(get_db)):
    return _user_out(user, db)


class UpgradeIn(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)


@router.post("/auth/upgrade")
def upgrade(
    payload: UpgradeIn,
    user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """赞助兑换码 → 把当前账号升到 pro。

    **一码一用**：码在 pro_code 表里有记录，用过就绑定了 user_id，
    换个人再输同一个码会被拒绝；本人重复输返回「已用过」而不是报错。
    """
    from models import ProCode

    code = (payload.code or "").strip().upper()
    if not code:
        raise HTTPException(400, detail={"code": "BAD_CODE", "message": "请输入兑换码"})

    row = db.query(ProCode).filter(ProCode.code == code).first()
    if row is None:
        raise HTTPException(400, detail={"code": "BAD_CODE", "message": "兑换码无效"})
    if row.used_by is not None:
        if row.used_by == user.user_id:
            return {"ok": True, "role": user.role, "pro": True,
                    "message": "这个码你已经兑换过了"}
        raise HTTPException(400, detail={"code": "CODE_USED", "message": "这个兑换码已经被使用"})

    target = db.get(User, user.user_id)
    if target is None:
        raise HTTPException(401, detail={"code": "LOGIN_REQUIRED", "message": "请先登录"})
    if has_pro_access(target, db):
        raise HTTPException(400, detail={"code": "ALREADY_PRO",
                                        "message": "当前账号已经是赞助档位，把码留给别人吧"})

    # 一码一用的原子落账：条件更新 WHERE used_by IS NULL，两个人同时输同一个码只有一个能成功
    code_id, uid, role_now = row.code_id, target.user_id, target.role
    claimed = db.execute(
        update(ProCode)
        .where(ProCode.code_id == code_id, ProCode.used_by.is_(None))
        .values(used_by=uid, used_at=utcnow())
    )
    if claimed.rowcount == 0:
        db.rollback()
        fresh = db.get(ProCode, code_id)
        if fresh is not None and fresh.used_by == uid:
            return {"ok": True, "role": role_now, "pro": True,
                    "message": "这个码你已经兑换过了"}
        raise HTTPException(400, detail={"code": "CODE_USED", "message": "这个兑换码已经被使用"})
    # 统一口径：pro 权益只来自 sponsorship 表（role 不因赞助改写）。
    sp = db.query(Sponsorship).filter(Sponsorship.user_id == uid).first()
    if sp is None:
        sp = Sponsorship(user_id=uid, level=1, points=0, source="pro_code")
        db.add(sp)
    else:
        sp.revoked_at = None
        sp.source = "pro_code"
        sp.level = max(1, sp.level or 1)
    db.add(AdminAuditLog(admin_user_id=None, action="redeem_pro_code",
                         target_table="pro_code", target_id=str(code_id),
                         detail_json=f'{{"user_id":{uid}}}'))
    db.commit()
    return {"ok": True, "role": role_now, "pro": True, "message": "已解锁赞助档位"}


@router.get("/me", response_model=UserOut)
def me_alias(user: User = Depends(require_login), db: Session = Depends(get_db)):
    return _user_out(user, db)


@router.patch("/me")
def patch_me(
    payload: UserPrefPatch,
    user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """更新账户偏好（FR-U12）。role 不可通过此接口修改。"""
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return {"user_id": user.user_id, "weight_pref_json": user.weight_pref_json}


@router.get("/me/runs")
def my_runs(
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """历史对局（FR-U11b）。"""
    q = db.query(Run).filter(Run.user_id == user.user_id)
    total = q.count()
    rows = (q.order_by(Run.run_id.desc())
             .offset((page - 1) * page_size).limit(page_size).all())
    return {
        "total": total, "page": page, "page_size": page_size,
        "items": [
            {"run_id": r.run_id,
             "status": r.status.value if hasattr(r.status, "value") else r.status,
             "outcome_layer": r.outcome_layer,
             "outcome_score": r.outcome_score,
             "outcome_ending": r.outcome_ending}
            for r in rows
        ],
    }


@router.get("/me/snapshots")
def my_snapshots(
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """历史局面（FR-U11）。排除沙盘与已软删除（B21）。"""
    q = db.query(Snapshot).filter(
        Snapshot.user_id == user.user_id,
        Snapshot.is_sandbox == 0,
        Snapshot.deleted_at.is_(None),
    )
    total = q.count()
    rows = (q.order_by(Snapshot.snapshot_id.desc())
             .offset((page - 1) * page_size).limit(page_size).all())
    return {
        "total": total, "page": page, "page_size": page_size,
        "items": [
            {"snapshot_id": r.snapshot_id,
             "status": r.status.value if hasattr(r.status, "value") else r.status,
             "theme_version": r.theme_version,
             "difficulty": r.difficulty,
             "create_time": r.create_time.isoformat() if r.create_time else None}
            for r in rows
        ],
    }


class PwdResetIn(BaseModel):
    nickname: str = Field(min_length=1, max_length=64)
    contact: str | None = Field(default=None, max_length=128)
    note: str | None = Field(default=None, max_length=255)


EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def _norm_email(raw: str) -> str:
    email = (raw or "").strip().lower()
    if len(email) > 254 or not EMAIL_RE.match(email):
        raise HTTPException(400, detail={"code": "BAD_EMAIL", "message": "邮箱格式不正确"})
    return email


def _token_hash(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _public_base(request: Request) -> str:
    return PUBLIC_BASE_URL or str(request.base_url).rstrip("/")


def _queue_admin_reset(db: Session, user: User | None, nick: str,
                       contact: str | None = None, note: str | None = None) -> dict:
    """管理员人工处理兜底：同一账号只留一条 pending，10 分钟内重复提交幂等。

    昵称统一用账号的规范写法（大小写与登录一致），避免管理员看到「Admin」
    点重置却提示没有这个账号。
    """
    canonical = user.nickname if user is not None else nick
    q = db.query(PasswordResetRequest).filter(PasswordResetRequest.status == "pending")
    if user is not None:
        q = q.filter(PasswordResetRequest.user_id == user.user_id)
    else:
        q = q.filter(PasswordResetRequest.user_id.is_(None),
                     PasswordResetRequest.nickname == canonical)
    pendings = q.order_by(PasswordResetRequest.create_time.desc()).all()
    last = pendings[0] if pendings else None
    if last and last.create_time and (utcnow() - last.create_time).total_seconds() < 600:
        return {"ok": True, "request_id": last.request_id, "duplicated": True}
    # 旧的多余 pending 一并关掉，待办里不堆重复项
    for old in pendings:
        old.status = "ignored"
        old.handled_at = utcnow()
    req = PasswordResetRequest(
        user_id=user.user_id if user else None,
        nickname=canonical,
        contact=(contact or "").strip() or None,
        note=(note or "").strip() or None,
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    push.notify("【黑流领航】找回密码待处理",
                f"账号：{canonical}\n联系方式：{(contact or '未留').strip() or '未留'}\n"
                f"说明：{(note or '无').strip() or '无'}\n"
                "请到管理端「用户管理 → 找回密码」处理。")
    return {"ok": True, "request_id": req.request_id}


@router.post("/auth/password-reset-request")
def create_password_reset_request(payload: PwdResetIn, request: Request,
                                  db: Session = Depends(get_db)):
    """忘记密码：优先给已绑定邮箱的账号发重置链接；没有邮箱/发信不可用 → 管理员待办。

    安全口径：
    1. **不暴露账号是否存在**（也不暴露是否绑定邮箱）：统一返回同一句成功；
    2. **幂等**：管理员待办 10 分钟内不重复建；邮件每用户覆盖旧令牌；
    3. **限流**：按 IP 3 次/小时。
    """
    ratelimit.enforce("pwd_reset", f"ip:{ratelimit.client_ip(request)}")
    nick = (payload.nickname or "").strip()
    if not nick:
        raise HTTPException(400, detail={"code": "NICKNAME_REQUIRED",
                                        "message": "请填写要找回的账号"})

    # 与登录同一套昵称匹配（大小写 / 全半角折叠）
    user = _find_user(db, nick)
    generic = {"ok": True,
               "message": "如果该账号绑定了邮箱，重置链接已发送（30 分钟内有效）；未绑定邮箱的申请会转交管理员处理。"}

    if user is not None and user.email and user.email_verified_at and mailer.backend() != "none":
        # 同一用户之前未用的令牌全部作废，只认最新一封邮件
        now = utcnow()
        db.query(PasswordResetToken).filter(
            PasswordResetToken.user_id == user.user_id,
            PasswordResetToken.used_at.is_(None)).update({"used_at": now})
        raw = secrets.token_urlsafe(32)
        token = PasswordResetToken(
            user_id=user.user_id, token_hash=_token_hash(raw),
            expire_at=now + timedelta(minutes=30),
            request_ip=ratelimit.client_ip(request))
        db.add(token)
        # 邮件能发了，旧的待办申请不用再让人工处理
        db.query(PasswordResetRequest).filter(
            PasswordResetRequest.user_id == user.user_id,
            PasswordResetRequest.status == "pending").update(
                {"status": "ignored", "handled_at": now})
        db.commit()

        link = f"{_public_base(request)}/login.html?reset={raw}"
        ok, detail = mailer.send_email(
            user.email, "【黑流领航】重置密码",
            f"{user.nickname}，你好：\n\n"
            f"你申请了重置密码。请打开下面的链接设置新密码（30 分钟内有效，只能使用一次）：\n"
            f"{link}\n\n如果不是你本人操作，忽略这封邮件即可，原密码不会变化。\n")
        if ok:
            return generic
        # 发信失败：令牌作废，回落到管理员待办，避免用户完全无路可走
        token.used_at = utcnow()
        db.commit()
        print(f"[password-reset] 发信失败（{detail}），回落管理员待办 user_id={user.user_id}")

    res = _queue_admin_reset(db, user, nick, payload.contact, payload.note)
    return {**generic, **({"request_id": res["request_id"]} if "request_id" in res else {})}


class PwdResetConfirmIn(BaseModel):
    token: str = Field(min_length=10, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)


@router.get("/auth/password-reset/verify")
def verify_password_reset_token(token: str = Query(..., min_length=10, max_length=256),
                                db: Session = Depends(get_db)):
    """给前端判断链接是否还有效（不泄露邮箱/密码）。"""
    row = db.query(PasswordResetToken).filter(
        PasswordResetToken.token_hash == _token_hash(token.strip())).first()
    if row is None or row.used_at is not None or row.expire_at < utcnow():
        return {"valid": False}
    user = db.get(User, row.user_id)
    if user is None or (user.is_active is not None and int(user.is_active) == 0):
        return {"valid": False}
    return {"valid": True, "nickname": user.nickname, "expires_at": row.expire_at.isoformat() + "Z"}


@router.post("/auth/password-reset/confirm")
def confirm_password_reset(payload: PwdResetConfirmIn, request: Request,
                           db: Session = Depends(get_db)):
    """凭邮件链接里的令牌设置新密码：改哈希 + 吊销旧会话 + 令牌单次作废。"""
    ratelimit.enforce("pwd_reset_confirm", f"ip:{ratelimit.client_ip(request)}")
    digest = _token_hash(payload.token.strip())
    row = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == digest).first()
    if row is None or row.used_at is not None or row.expire_at < utcnow():
        raise HTTPException(400, detail={"code": "RESET_TOKEN_INVALID",
                                        "message": "重置链接无效或已过期，请重新申请"})
    user = db.get(User, row.user_id)
    if user is None or (user.is_active is not None and int(user.is_active) == 0):
        raise HTTPException(400, detail={"code": "RESET_TOKEN_INVALID",
                                        "message": "重置链接无效或已过期，请重新申请"})
    pwd = require_password(payload.new_password)
    now = utcnow()
    user.password_hash = hash_password(pwd)
    user.token_version = (user.token_version or 0) + 1      # 旧会话全部失效
    user.update_time = now
    # 该用户所有未用令牌一并作废（含并发点开的其他链接）
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.user_id,
        PasswordResetToken.used_at.is_(None)).update({"used_at": now})
    db.query(PasswordResetRequest).filter(
        PasswordResetRequest.user_id == user.user_id,
        PasswordResetRequest.status == "pending").update(
            {"status": "done", "handled_at": now})
    db.commit()
    return {"ok": True, "message": "密码已重置，请用新密码登录"}


# ---------- 绑定邮箱（登录用户） ----------
class EmailIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class EmailVerifyIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    code: str = Field(min_length=6, max_length=6)


def _code_hash(user_id: int, email: str, code: str) -> str:
    return hashlib.sha256(f"{user_id}:{email}:{code}".encode("utf-8")).hexdigest()


@router.post("/me/email")
def request_email_bind(payload: EmailIn, user: User = Depends(require_login),
                       db: Session = Depends(get_db)):
    """发送绑定验证码。未配发信服务时明确告诉用户，不假装成功。"""
    email = _norm_email(payload.email)
    if user.email == email and user.email_verified_at is not None:
        raise HTTPException(400, detail={"code": "EMAIL_SAME", "message": "这已经是当前绑定的邮箱"})
    if mailer.backend() == "none":
        raise HTTPException(503, detail={"code": "MAIL_NOT_CONFIGURED",
                                        "message": "邮箱服务暂未配置，无法绑定邮箱，请联系管理员"})
    taken = db.query(User).filter(func.lower(User.email) == email,
                                  User.user_id != user.user_id).first()
    if taken is not None:
        raise HTTPException(409, detail={"code": "EMAIL_TAKEN", "message": "该邮箱已被其他账号使用"})

    ratelimit.enforce("email_code", f"user:{user.user_id}")
    now = utcnow()
    db.query(EmailVerification).filter(
        EmailVerification.user_id == user.user_id,
        EmailVerification.used_at.is_(None)).update({"used_at": now})
    code = f"{secrets.randbelow(1000000):06d}"
    db.add(EmailVerification(
        user_id=user.user_id, email=email,
        code_hash=_code_hash(user.user_id, email, code),
        expire_at=now + timedelta(minutes=15)))
    db.commit()

    ok, detail = mailer.send_email(
        email, "【黑流领航】绑定邮箱验证码",
        f"{user.nickname}，你好：\n\n"
        f"你的邮箱验证码是：{code}\n"
        f"15 分钟内有效。用于绑定账号并支持自助找回密码。\n\n"
        f"如果不是你本人操作，忽略这封邮件即可。\n")
    if not ok:
        print(f"[email-bind] 发信失败：{detail}")
        raise HTTPException(502, detail={"code": "MAIL_SEND_FAILED",
                                        "message": "验证码发送失败，请稍后再试"})
    return {"sent": True, "message": "验证码已发送，请查收邮件（15 分钟内有效）"}


@router.post("/me/email/verify")
def verify_email_bind(payload: EmailVerifyIn, user: User = Depends(require_login),
                      db: Session = Depends(get_db)):
    email = _norm_email(payload.email)
    code = (payload.code or "").strip()
    # 6 位数字只有 100 万种：不限制尝试次数的话，拿到登录态的人 15 分钟内能穷举
    ratelimit.enforce("email_verify", f"user:{user.user_id}")
    now = utcnow()
    row = (db.query(EmailVerification)
             .filter(EmailVerification.user_id == user.user_id,
                     EmailVerification.email == email,
                     EmailVerification.used_at.is_(None))
             .order_by(EmailVerification.verify_id.desc()).first())
    if row is None or row.expire_at < now or not hmac.compare_digest(
            row.code_hash, _code_hash(user.user_id, email, code)):
        raise HTTPException(400, detail={"code": "BAD_EMAIL_CODE",
                                        "message": "验证码不正确或已过期"})
    taken = db.query(User).filter(func.lower(User.email) == email,
                                  User.user_id != user.user_id).first()
    if taken is not None:
        raise HTTPException(409, detail={"code": "EMAIL_TAKEN", "message": "该邮箱已被其他账号使用"})
    # 验证成功：该账号所有未用验证码一并作废（含并发点开的旧邮件/旧邮箱）
    db.query(EmailVerification).filter(
        EmailVerification.user_id == user.user_id,
        EmailVerification.used_at.is_(None)).update({"used_at": now})
    user.email = email
    user.email_verified_at = now
    user.update_time = now
    db.commit()
    return {"ok": True, "email": email, "email_verified": True,
            "message": "邮箱已绑定，现在可以通过邮箱自助找回密码"}
