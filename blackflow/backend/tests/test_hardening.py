"""E3 令牌吊销 / E4 配额与清理 / E5 置信度字段 / E6 时间与词条校验。"""
import io
import os
import datetime

import pytest
from sqlalchemy.exc import IntegrityError

import config
import storage
from conftest import make_user, auth_headers
from models import ImageAsset, User, Correction, CorrectionStatus, FieldConfidence, Snapshot, SnapshotStatus
from security import create_token

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


# ---------- E3：登出 / 吊销 ----------
def test_logout_invalidates_old_token(client, db):
    u = make_user(db, nickname="登出测试", password="Passw0rd!")
    r = client.post("/api/auth/login", json={"nickname": "登出测试", "password": "Passw0rd!"})
    token = r.json()["token"]
    H = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/me", headers=H).status_code == 200

    assert client.post("/api/auth/logout", headers=H).status_code == 200
    assert client.get("/api/me", headers=H).status_code == 401, "登出后旧令牌必须立即失效"


def test_relogin_after_logout_works(client, db):
    make_user(db, nickname="再登录", password="Passw0rd!")
    t1 = client.post("/api/auth/login", json={"nickname": "再登录", "password": "Passw0rd!"}).json()["token"]
    client.post("/api/auth/logout", headers={"Authorization": f"Bearer {t1}"})
    t2 = client.post("/api/auth/login", json={"nickname": "再登录", "password": "Passw0rd!"}).json()["token"]
    assert client.get("/api/me", headers={"Authorization": f"Bearer {t2}"}).status_code == 200


def test_admin_can_revoke_user_tokens(client, db):
    victim = make_user(db, role="player")
    admin = make_user(db, role="admin")
    token = create_token(victim.user_id, victim.token_version)
    H = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/me", headers=H).status_code == 200

    r = client.post(f"/api/admin/users/{victim.user_id}/revoke-tokens",
                    headers=auth_headers(admin))
    assert r.status_code == 200
    assert client.get("/api/me", headers=H).status_code == 401


def test_old_version_token_rejected(db):
    u = make_user(db)
    token = create_token(u.user_id, 0)
    u.token_version = 5
    db.commit()
    from deps import get_user_id
    assert get_user_id(authorization=f"Bearer {token}", db=db) == 0


def test_non_admin_cannot_revoke(client, db):
    a, b = make_user(db), make_user(db)
    r = client.post(f"/api/admin/users/{b.user_id}/revoke-tokens", headers=auth_headers(a))
    assert r.status_code == 403


# ---------- E4：配额与清理 ----------
def test_upload_quota_enforced(client, db, monkeypatch):
    u = make_user(db)
    monkeypatch.setattr(config, "UPLOAD_QUOTA_MB", 0)
    r = client.post("/api/images", files={"file": ("a.png", io.BytesIO(PNG), "image/png")},
                    headers=auth_headers(u))
    assert r.status_code == 413
    assert r.json()["detail"]["code"] == "QUOTA_EXCEEDED"


def test_upload_records_size(client, db):
    u = make_user(db)
    r = client.post("/api/images", files={"file": ("a.png", io.BytesIO(PNG), "image/png")},
                    headers=auth_headers(u))
    assert r.status_code == 201
    row = db.query(ImageAsset).filter(ImageAsset.user_id == u.user_id).first()
    assert row.size_bytes == len(PNG)


def test_purge_dry_run_then_delete(client, db, tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "UPLOAD_DIR", str(tmp_path))
    u = make_user(db)
    old_file = tmp_path / "old.png"
    old_file.write_bytes(PNG)
    db.add(ImageAsset(user_id=u.user_id, sha256="a", storage_path="old.png", size_bytes=len(PNG),
                      create_time=datetime.datetime(2020, 1, 1)))
    db.commit()

    dry = storage.purge_old_uploads(db, days=30, dry_run=True)
    assert dry["candidates"] == 1 and dry["deleted_rows"] == 0 and old_file.exists()

    real = storage.purge_old_uploads(db, days=30, dry_run=False)
    assert real["deleted_rows"] == 1 and real["deleted_files"] == 1
    assert not old_file.exists()
    assert db.query(ImageAsset).count() == 0


# ---------- E5：置信度字段 + 审核人 ----------
def test_field_confidence_can_locate_subject(db):
    u = make_user(db)
    snap = Snapshot(user_id=u.user_id, status=SnapshotStatus.RECOGNIZED,
                    theme_version="t", target_hp=8, hope=6, originium=6,
                    action_point=6, global_conf=1.0)
    db.add(snap); db.flush()
    db.add(FieldConfidence(snapshot_id=snap.snapshot_id, subject_type="node",
                           subject_id=3, field_path="node_type",
                           value_json='"\u4f5c\u6218"', conf=0.91))
    db.commit()
    row = db.query(FieldConfidence).first()
    assert (row.subject_type, row.subject_id, row.field_path) == ("node", 3, "node_type")


def test_field_confidence_unique_per_subject_field(db):
    u = make_user(db)
    snap = Snapshot(user_id=u.user_id, status=SnapshotStatus.RECOGNIZED,
                    theme_version="t", target_hp=8, hope=6, originium=6,
                    action_point=6, global_conf=1.0)
    db.add(snap); db.flush()
    for _ in range(2):
        db.add(FieldConfidence(snapshot_id=snap.snapshot_id, subject_type="node",
                               subject_id=7, field_path="hope", conf=0.9))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_correction_review_records_reviewer(client, db):
    admin = make_user(db, role="admin")
    u = make_user(db)
    snap = Snapshot(user_id=u.user_id, status=SnapshotStatus.RECOGNIZED,
                    theme_version="t", target_hp=8, hope=6, originium=6,
                    action_point=6, global_conf=1.0)
    db.add(snap); db.flush()
    c = Correction(snapshot_id=snap.snapshot_id, field_path="hope",
                   old_value="6", new_value="5", status=CorrectionStatus.PENDING)
    db.add(c); db.commit()

    r = client.post(f"/api/corrections/{c.correction_id}/review",
                    json={"approve": True}, headers=auth_headers(admin))
    assert r.status_code == 200
    db.expire_all()
    row = db.get(Correction, c.correction_id)
    assert row.reviewer_id == admin.user_id and row.review_time is not None


# ---------- E6：时间与词条校验 ----------
def test_utcnow_is_naive_utc():
    from timeutil import utcnow
    now = utcnow()
    assert now.tzinfo is None
    import time as _t
    assert abs(_t.time() - now.replace(tzinfo=datetime.timezone.utc).timestamp()) < 5


def test_lexicon_rejects_wrong_type(client, db):
    admin = make_user(db, role="admin")
    r = client.post("/api/lexicon/operator", json={"name": 123, "profession": "近卫"},
                    headers=auth_headers(admin))
    assert r.status_code == 400
    assert r.json()["detail"]["code"] == "BAD_FIELD_TYPE"


def test_lexicon_requires_not_null_fields(client, db):
    admin = make_user(db, role="admin")
    r = client.post("/api/lexicon/operator", json={"profession": "近卫"},
                    headers=auth_headers(admin))
    assert r.status_code == 400
    assert r.json()["detail"]["code"] == "MISSING_FIELD"
