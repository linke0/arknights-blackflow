"""一次性逻辑回归：邮箱验证码（可重试 / 单次 / 防穷举）、赞助兑换码（一码一用）。"""
import glob
import os
import re

from conftest import make_user, auth_headers
from models import ProCode, Sponsorship


def _latest_outbox():
    d = os.environ["BLACKFLOW_MAIL_OUTBOX"]
    files = sorted(glob.glob(os.path.join(d, "*.eml")), key=os.path.getmtime)
    return open(files[-1], encoding="utf-8").read()


def _send_email_code(client, user, email="bind@example.com"):
    h = auth_headers(user)
    r = client.post("/api/me/email", json={"email": email}, headers=h)
    assert r.status_code == 200, r.text
    code = re.search(r"验证码是：(\d{6})", _latest_outbox()).group(1)
    return h, code


def test_email_verify_retry_then_single_use(client, db):
    u = make_user(db, password="Passw0rd!")
    h, code = _send_email_code(client, u, "retry@example.com")
    wrong = "000000" if code != "000000" else "111111"

    # 输错几次不会把码废掉，仍可用正确验证码完成绑定
    for _ in range(3):
        r = client.post("/api/me/email/verify",
                        json={"email": "retry@example.com", "code": wrong}, headers=h)
        assert r.status_code == 400 and r.json()["detail"]["code"] == "BAD_EMAIL_CODE"
    r = client.post("/api/me/email/verify",
                    json={"email": "retry@example.com", "code": code}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["email_verified"] is True

    # 验证码一次性：同一个码第二次用被拒
    r2 = client.post("/api/me/email/verify",
                     json={"email": "retry@example.com", "code": code}, headers=h)
    assert r2.status_code == 400 and r2.json()["detail"]["code"] == "BAD_EMAIL_CODE"


def test_email_verify_rate_limited_after_ten_attempts(client, db):
    u = make_user(db, password="Passw0rd!")
    h, code = _send_email_code(client, u, "limit@example.com")
    wrong = "000000" if code != "000000" else "111111"

    for _ in range(10):
        r = client.post("/api/me/email/verify",
                        json={"email": "limit@example.com", "code": wrong}, headers=h)
        assert r.status_code == 400, r.text

    # 第 11 次即使填对也被限流挡住：6 位码不能靠这 15 分钟窗口穷举
    r = client.post("/api/me/email/verify",
                    json={"email": "limit@example.com", "code": code}, headers=h)
    assert r.status_code == 429 and r.json()["detail"]["code"] == "RATE_LIMITED"


def test_pro_code_is_one_time_across_users(client, db):
    sup = make_user(db, role="admin")
    sup.is_super = 1
    db.commit()
    db.refresh(sup)

    r = client.post("/api/admin/users/pro-codes", json={"count": 1, "note": "t"},
                    headers=auth_headers(sup))
    assert r.status_code in (200, 201), r.text
    code = r.json()["codes"][0]

    a = make_user(db, password="Passw0rd!")
    b = make_user(db, password="Passw0rd!")

    r = client.post("/api/auth/upgrade", json={"code": code}, headers=auth_headers(a))
    assert r.status_code == 200 and r.json()["pro"] is True

    # 第二个人（哪怕大小写/空格不同）兑换同一个码 → 已被使用
    r = client.post("/api/auth/upgrade", json={"code": "  " + code.lower() + " "},
                    headers=auth_headers(b))
    assert r.status_code == 400 and r.json()["detail"]["code"] == "CODE_USED"

    # 本人重复兑换：幂等提示已兑换过，不会新建第二条赞助
    r = client.post("/api/auth/upgrade", json={"code": code}, headers=auth_headers(a))
    assert r.status_code == 200 and "已经兑换过" in r.json()["message"]

    row = db.query(ProCode).filter(ProCode.code == code).first()
    assert row is not None and row.used_by == a.user_id and row.used_at is not None
    assert db.query(Sponsorship).filter(Sponsorship.user_id == a.user_id).count() == 1
    assert db.query(Sponsorship).filter(Sponsorship.user_id == b.user_id).count() == 0
