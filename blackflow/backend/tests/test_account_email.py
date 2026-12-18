"""邮箱绑定 + 自助找回密码（邮件令牌）+ 管理员兜底统一口径。"""
import os
import re
import glob

from conftest import make_user, auth_headers
from models import PasswordResetRequest, PasswordResetToken, Sponsorship, User


def _outbox_texts():
    d = os.environ["BLACKFLOW_MAIL_OUTBOX"]
    files = sorted(glob.glob(os.path.join(d, "*.eml")), key=os.path.getmtime)
    return [open(f, encoding="utf-8").read() for f in files]


def _latest_outbox():
    d = os.environ["BLACKFLOW_MAIL_OUTBOX"]
    files = sorted(glob.glob(os.path.join(d, "*.eml")), key=os.path.getmtime)
    assert files, "outbox 里没有邮件"
    return open(files[-1], encoding="utf-8").read()


def _super(db):
    a = make_user(db, role="admin")
    a.is_super = 1
    db.commit(); db.refresh(a)
    return a


def test_email_bind_and_self_service_reset(client, db):
    u = make_user(db, nickname="MailUser", password="OldPass123")
    h = auth_headers(u)

    r = client.post("/api/me/email", json={"email": "MailUser@Example.com"}, headers=h)
    assert r.status_code == 200, r.text
    mail = _latest_outbox()
    code = re.search(r"验证码是：(\d{6})", mail).group(1)

    r = client.post("/api/me/email/verify",
                    json={"email": "mailuser@example.com", "code": code}, headers=h)
    assert r.status_code == 200, r.text
    db.refresh(u)
    assert u.email == "mailuser@example.com" and u.email_verified_at is not None

    me = client.get("/api/auth/me", headers=h).json()
    assert me["email"] == "mailuser@example.com" and me["email_verified"] is True

    # 忘记密码：昵称大小写不同也能命中同一个账号并走邮件
    r = client.post("/api/auth/password-reset-request", json={"nickname": "mailuser"})
    assert r.status_code == 200, r.text
    assert "如果该账号绑定了邮箱" in r.json()["message"]
    mail = _latest_outbox()
    tok = re.search(r"reset=([A-Za-z0-9_\-]+)", mail).group(1)

    assert client.get(f"/api/auth/password-reset/verify?token={tok}").json()["valid"] is True

    r = client.post("/api/auth/password-reset/confirm",
                    json={"token": tok, "new_password": "NewPass456"})
    assert r.status_code == 200, r.text

    # 旧密码失效，新密码可登录
    assert client.post("/api/auth/login",
                       json={"nickname": "mailuser", "password": "OldPass123"}).status_code == 401
    r = client.post("/api/auth/login", json={"nickname": "MAILUSER", "password": "NewPass456"})
    assert r.status_code == 200, r.text

    # 令牌单次使用 + 旧会话失效（改密 token_version+1）
    assert client.get(f"/api/auth/password-reset/verify?token={tok}").json()["valid"] is False
    assert client.post("/api/auth/password-reset/confirm",
                       json={"token": tok, "new_password": "OtherPass789"}).status_code == 400
    assert client.get("/api/auth/me", headers=h).status_code == 401

    # 库里只存哈希，不存明文令牌
    row = db.query(PasswordResetToken).filter(PasswordResetToken.user_id == u.user_id).first()
    assert row is not None and row.token_hash != tok and len(row.token_hash) == 64

    # 已走邮件流程，不应再堆管理员待办
    assert db.query(PasswordResetRequest).filter(
        PasswordResetRequest.status == "pending").count() == 0


def test_unbound_user_falls_back_to_admin_with_case_insensitive_nick(client, db):
    u = make_user(db, nickname="MixedCase", password="OldPass123")
    r = client.post("/api/auth/password-reset-request",
                    json={"nickname": "mixedcase", "note": "忘了"})
    assert r.status_code == 200, r.text
    req = db.query(PasswordResetRequest).filter(PasswordResetRequest.status == "pending").first()
    assert req is not None
    # 与登录一致：大小写不同也认得出，并落规范昵称
    assert req.user_id == u.user_id and req.nickname == "MixedCase"

    # 10 分钟内重复提交不产生第二条
    client.post("/api/auth/password-reset-request", json={"nickname": "MIXEDCASE"})
    assert db.query(PasswordResetRequest).filter(
        PasswordResetRequest.status == "pending").count() == 1

    # 管理员（超管）凭申请重置：昵称规范匹配，能成功
    admin = _super(db)
    r = client.post(f"/api/admin/users/password-requests/{req.request_id}/handle",
                    json={"action": "reset"}, headers=auth_headers(admin))
    assert r.status_code == 200, r.text
    temp = r.json()["temp_password"]
    assert client.post("/api/auth/login",
                       json={"nickname": "mixedcase", "password": temp}).status_code == 200


def test_reset_request_does_not_leak_account_existence(client, db):
    client.post("/api/auth/password-reset-request", json={"nickname": "nobody_xyz"})
    r = client.post("/api/auth/password-reset-request", json={"nickname": "Admin"})
    assert r.status_code == 200 and "如果该账号绑定了邮箱" in r.json()["message"]
