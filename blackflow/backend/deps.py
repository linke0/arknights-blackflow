"""依赖注入：从签名令牌取当前用户、权限校验、归属校验。

⚠️ v3.1 修正（C-01）：**不再读取 X-User-Id**。
唯一身份来源是 `Authorization: Bearer <token>`，令牌由 `security.create_token` 签发、
HMAC 校验且带过期时间。伪造用户 ID 不再可行。
"""
from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from database import get_db
import datetime

from timeutil import utcnow
from models import User, SnapshotShare, SharePermission, Sponsorship
from security import decode_token_payload


def get_user_id(authorization: str = Header(default=""),
                db: Session = Depends(get_db)) -> int:
    """解析 Bearer 令牌并校验版本；无效/过期/已吊销/缺失 → 0（游客）。

    吊销机制（E3）：令牌里带 `ver`，与 `user.token_version` 比对。
    登出或改密把 `token_version + 1`，所有已签发令牌立即失效——无需维护黑名单。
    """
    if not authorization.lower().startswith("bearer "):
        return 0
    payload = decode_token_payload(authorization[7:].strip())
    if not payload:
        return 0
    user = db.get(User, int(payload["uid"]))
    if user is None:
        return 0
    # 被禁用的账号：令牌还在有效期也不算数，立即降级为游客。
    # is_active 为 NULL 的老数据按「启用」处理，避免升级后把人锁在门外。
    if user.is_active is not None and int(user.is_active) == 0:
        return 0
    if int(payload.get("ver") or 0) != int(user.token_version or 0):
        return 0
    return user.user_id


def get_current_user(
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
) -> User | None:
    if user_id == 0:
        return None
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "message": "用户不存在"})
    return user


def require_login(user: User | None = Depends(get_current_user)) -> User:
    if user is None:
        raise HTTPException(status_code=401, detail={"code": "LOGIN_REQUIRED", "message": "请先登录"})
    return user


def require_admin(user: User = Depends(require_login)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail={"code": "FORBIDDEN", "message": "需要管理员权限"})
    return user


def is_super(user: User | None) -> bool:
    """是否超级管理员。老数据 is_super 可能是 NULL，按 0 处理。"""
    return bool(user is not None and int(user.is_super or 0) == 1)


def require_super(user: User = Depends(require_login)) -> User:
    """超级管理员专属：建号、删号、任免管理员。

    普通管理员只能看和管内容，不能给别人发管理员牌子 —— 否则
    「A 拉 B 当管理员，B 再把 A 删掉」这种循环就没法收敛。
    """
    if user.role != "admin" or not is_super(user):
        raise HTTPException(status_code=403,
                            detail={"code": "SUPER_REQUIRED", "message": "该操作仅限超级管理员"})
    return user


def has_pro_access(user: User | None, db: Session) -> bool:
    """是否具备 pro 能力（沙盘、自定义权重）。

    v3.3 规则：能力来源有两条，任一成立即可——
    1. `user.role` 为 pro / admin（后台授予）；
    2. 存在未撤销的赞助记录（**一次赞助，永久有效，不续费**）。
    赞助与账号角色解耦：撤销赞助不需要改 role，审计也能区分「买的」和「给的」。
    """
    if user is None:
        return False
    if user.role in ("pro", "admin"):
        return True
    vip = db.query(Sponsorship).filter(
        Sponsorship.user_id == user.user_id,
        Sponsorship.revoked_at.is_(None),
    ).first()
    if vip is None:
        return False
    if vip.expire_time is not None and vip.expire_time < utcnow():
        return False
    return True


def require_pro(user: User = Depends(require_login), db: Session = Depends(get_db)) -> User:
    """pro 专属接口用这个（沙盘、自定义权重）。"""
    if not has_pro_access(user, db):
        raise HTTPException(403, detail={"code": "PRO_REQUIRED",
                                         "message": "该功能需 pro 能力：后台授予，或一次性赞助本站"})
    return user


def assert_snapshot_access(snapshot, user_id: int, db: Session, write: bool = False):
    """局面访问校验：所有者；或被分享者（view 只读 / edit 可写）。

    自评审 P-38：此前只认 snapshot.user_id，被分享人仍 403，分享表是死的。
    """
    if user_id == 0:
        raise HTTPException(status_code=403,
                            detail={"code": "GUEST_FORBIDDEN", "message": "游客无权访问持久局面"})
    if getattr(snapshot, "deleted_at", None) is not None:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "局面已删除"})
    if snapshot.user_id == user_id:
        return

    share = db.query(SnapshotShare).filter(
        SnapshotShare.snapshot_id == snapshot.snapshot_id,
        SnapshotShare.to_user_id == user_id,
    ).first()
    if share is None:
        raise HTTPException(status_code=403,
                            detail={"code": "FORBIDDEN", "message": "无权访问他人局面"})
    if write and share.permission != SharePermission.EDIT:
        raise HTTPException(status_code=403,
                            detail={"code": "READ_ONLY_SHARE", "message": "该分享仅可查看，不能修改"})


def assert_snapshot_owner(snapshot, user_id: int, db: Session | None = None):
    """兼容旧调用名；带 session 时走「所有者或已分享」校验。"""
    if db is None:
        if user_id == 0:
            raise HTTPException(status_code=403,
                                detail={"code": "GUEST_FORBIDDEN", "message": "游客无权访问持久局面"})
        if snapshot.user_id != user_id:
            raise HTTPException(status_code=403,
                                detail={"code": "FORBIDDEN", "message": "无权访问他人局面"})
        return
    assert_snapshot_access(snapshot, user_id, db)
