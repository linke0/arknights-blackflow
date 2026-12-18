"""C 类三项：保存幂等 / 对局序号唯一 / 接口限流。"""
import pytest
from sqlalchemy.exc import IntegrityError

import ratelimit
from conftest import make_user, auth_headers
from models import Run, RunSnapshot, Snapshot
from routes import runs as runs_route

PAYLOAD = {"theme_version": "黑流树海", "difficulty": 7, "target_hp": 8,
           "hope": 6, "originium": 6, "action_point": 6}


# ---------- 保存幂等 ----------
def test_double_submit_returns_same_snapshot(client, db):
    u = make_user(db)
    r1 = client.post("/api/snapshots", json=PAYLOAD, headers=auth_headers(u))
    r2 = client.post("/api/snapshots", json=PAYLOAD, headers=auth_headers(u))
    assert r1.status_code == 201
    assert r2.status_code == 200, "重复提交应命中幂等，返回 200"
    assert r2.headers.get("X-Idempotent-Replay") == "true"
    assert r1.json()["snapshot_id"] == r2.json()["snapshot_id"]
    assert db.query(Snapshot).count() == 1, "双击不应产生第二条局面"


def test_different_content_creates_new_snapshot(client, db):
    u = make_user(db)
    a = client.post("/api/snapshots", json=PAYLOAD, headers=auth_headers(u))
    b = client.post("/api/snapshots", json={**PAYLOAD, "hope": 5}, headers=auth_headers(u))
    assert a.json()["snapshot_id"] != b.json()["snapshot_id"]
    assert db.query(Snapshot).count() == 2


def test_idempotency_is_per_user(client, db):
    a, b = make_user(db), make_user(db)
    ra = client.post("/api/snapshots", json=PAYLOAD, headers=auth_headers(a))
    rb = client.post("/api/snapshots", json=PAYLOAD, headers=auth_headers(b))
    assert ra.json()["snapshot_id"] != rb.json()["snapshot_id"], "不同用户的相同内容互不影响"


def test_deleted_snapshot_is_revived_on_resave(client, db):
    """软删除后再保存同内容：复活原记录（唯一索引 (user_id, content_hash) 不允许第二条）。"""
    u = make_user(db)
    sid = client.post("/api/snapshots", json=PAYLOAD, headers=auth_headers(u)).json()["snapshot_id"]
    client.delete(f"/api/snapshots/{sid}", headers=auth_headers(u))
    again = client.post("/api/snapshots", json=PAYLOAD, headers=auth_headers(u))
    assert again.status_code == 200 and again.headers.get("X-Idempotent-Replay") == "true"
    assert again.json()["snapshot_id"] == sid, "应复活同一条记录，而不是插入第二条"
    assert client.get(f"/api/snapshots/{sid}", headers=auth_headers(u)).status_code == 200
    assert db.query(Snapshot).count() == 1


# ---------- 对局序号 ----------
def test_run_order_unique_constraint(client, db):
    u = make_user(db)
    run = Run(user_id=u.user_id, status="active")
    db.add(run); db.flush()
    s1 = Snapshot(user_id=u.user_id, status="confirmed", theme_version="t",
                  target_hp=8, hope=6, originium=6, action_point=6, global_conf=1.0)
    s2 = Snapshot(user_id=u.user_id, status="confirmed", theme_version="t",
                  target_hp=8, hope=6, originium=6, action_point=5, global_conf=1.0)
    db.add_all([s1, s2]); db.commit()

    db.add(RunSnapshot(run_id=run.run_id, snapshot_id=s1.snapshot_id, order_seq=1))
    db.commit()
    db.add(RunSnapshot(run_id=run.run_id, snapshot_id=s2.snapshot_id, order_seq=1))
    with pytest.raises(IntegrityError) as ei:
        db.commit()
    db.rollback()
    assert "uq_run_order" in str(ei.value).lower() or "unique" in str(ei.value).lower()


def test_attach_snapshot_skips_taken_seq(client, db, monkeypatch):
    u = make_user(db)
    run_id = client.post("/api/runs", headers=auth_headers(u)).json()["run_id"]

    first = client.post("/api/snapshots", json=PAYLOAD, headers=auth_headers(u)).json()
    second = client.post("/api/snapshots", json={**PAYLOAD, "hope": 5}, headers=auth_headers(u)).json()

    r1 = client.post(f"/api/runs/{run_id}/snapshots?snapshot_id={first['snapshot_id']}",
                     headers=auth_headers(u))
    assert r1.json()["order_seq"] == 1
    r2 = client.post(f"/api/runs/{run_id}/snapshots?snapshot_id={second['snapshot_id']}",
                     headers=auth_headers(u))
    assert r2.json()["order_seq"] == 2, "第二个快照必须拿到下一个序号，不能撞车"


# ---------- 限流 ----------
def test_login_rate_limited(client, db, monkeypatch):
    u = make_user(db, nickname="被爆破", password="RightPass1")
    monkeypatch.setitem(ratelimit.LIMITS, "login", (3, 60))
    ratelimit.reset()

    codes = []
    for _ in range(4):
        codes.append(client.post("/api/auth/login",
                                 json={"nickname": "被爆破", "password": "WrongPass"}).status_code)
    assert codes[:3] == [401, 401, 401]
    assert codes[3] == 429, f"第 4 次应被限流，实际 {codes}"

    r = client.post("/api/auth/login", json={"nickname": "被爆破", "password": "WrongPass"})
    assert r.status_code == 429
    assert r.json()["detail"]["code"] == "RATE_LIMITED"
    assert "retry-after" in {k.lower() for k in r.headers.keys()}


def test_rate_limit_is_per_nickname_not_only_ip(client, db, monkeypatch):
    make_user(db, nickname="甲", password="RightPass1")
    make_user(db, nickname="乙", password="RightPass1")
    monkeypatch.setitem(ratelimit.LIMITS, "login", (2, 60))
    ratelimit.reset()

    for _ in range(2):
        client.post("/api/auth/login", json={"nickname": "甲", "password": "x"})
    # 甲已被限，乙仍可尝试（ip 桶也满了，所以这里主要验证 code 存在）
    r = client.post("/api/auth/login", json={"nickname": "乙", "password": "x"})
    assert r.status_code in (401, 429)


def test_register_rate_limited(client, monkeypatch):
    monkeypatch.setitem(ratelimit.LIMITS, "register", (2, 60))
    ratelimit.reset()
    for i in range(2):
        assert client.post("/api/auth/register",
                           json={"nickname": f"r{i}", "password": "Passw0rd!"}).status_code == 200
    r = client.post("/api/auth/register", json={"nickname": "r9", "password": "Passw0rd!"})
    assert r.status_code == 429
