"""赞助制 pro 权益（v3.3）+ 列改名迁移。"""
import os
import sqlite3

import pytest
from sqlalchemy import create_engine, inspect

from conftest import make_user, auth_headers
from models import AdminAuditLog, Snapshot, Sponsorship
from migrations import _rename_legacy_columns

GRAPH = {
    "nodes": [{"key": "a", "node_type": "安全屋", "state": "explored"},
              {"key": "b", "node_type": "作战"},
              {"key": "d", "node_type": "险路尽头"}],
    "edges": [{"from_key": "a", "to_key": "b"}, {"from_key": "b", "to_key": "d"}],
    "current_key": "a",
}


def _ready(client, db, user):
    sid = client.post("/api/snapshots", json={"theme_version": "t", "target_hp": 8,
                                              "hope": 6, "originium": 6, "action_point": 6},
                      headers=auth_headers(user)).json()["snapshot_id"]
    client.post(f"/api/snapshots/{sid}/confirm", headers=auth_headers(user))
    client.post(f"/api/snapshots/{sid}/graph", json=GRAPH, headers=auth_headers(user))
    return sid


def test_player_has_no_pro_rights(client, db):
    u = make_user(db, role="player")
    assert client.post("/api/sandboxes", json={"theme_version": "t", "target_hp": 8,
                                              "action_point": 6},
                       headers=auth_headers(u)).status_code == 403
    ent = client.get("/api/me/entitlements", headers=auth_headers(u)).json()
    assert ent["pro"] is False and ent["sources"] == []


def _super_admin(db):
    a = make_user(db, role="admin")
    a.is_super = 1
    db.commit()
    db.refresh(a)
    return a


def test_sponsorship_grants_pro_and_revoke_removes_it(client, db):
    player = make_user(db, role="player")
    admin = _super_admin(db)

    r = client.post("/api/admin/sponsorships",
                    json={"user_id": player.user_id, "level": 1}, headers=auth_headers(admin))
    assert r.status_code == 201, r.text
    assert r.json()["pro"] is True

    ent = client.get("/api/me/entitlements", headers=auth_headers(player)).json()
    assert ent["pro"] is True and "sponsorship:level1" in ent["sources"]
    assert ent["role"] == "player", "赞助不应改写角色"

    assert client.post("/api/sandboxes", json={"theme_version": "t", "target_hp": 8,
                                              "action_point": 6},
                       headers=auth_headers(player)).status_code == 201

    assert client.delete(f"/api/admin/sponsorships/{player.user_id}",
                         headers=auth_headers(admin)).status_code == 200
    assert client.post("/api/sandboxes", json={"theme_version": "t", "target_hp": 8,
                                              "action_point": 6},
                       headers=auth_headers(player)).status_code == 403
    assert client.get("/api/me/entitlements",
                      headers=auth_headers(player)).json()["pro"] is False


def test_sponsorship_enables_custom_weights(client, db):
    player = make_user(db, role="player")
    admin = _super_admin(db)
    sid = _ready(client, db, player)

    body = {"mode": "custom", "weights": '{"risk":0.9}'}
    assert client.post(f"/api/snapshots/{sid}/routes:recommend", json=body,
                       headers=auth_headers(player)).status_code == 403

    client.post("/api/admin/sponsorships", json={"user_id": player.user_id},
                headers=auth_headers(admin))
    assert client.post(f"/api/snapshots/{sid}/routes:recommend", json=body,
                       headers=auth_headers(player)).status_code == 200


def test_sponsorship_is_idempotent_and_single_record(client, db):
    player = make_user(db, role="player")
    admin = _super_admin(db)
    client.post("/api/admin/sponsorships", json={"user_id": player.user_id, "level": 1},
                headers=auth_headers(admin))
    r = client.post("/api/admin/sponsorships", json={"user_id": player.user_id, "level": 3},
                    headers=auth_headers(admin))
    assert r.status_code == 201 and r.json()["level"] == 3
    assert db.query(Sponsorship).filter(Sponsorship.user_id == player.user_id).count() == 1
    assert db.query(AdminAuditLog).count() >= 2


def test_sponsorship_admin_only(client, db):
    player = make_user(db, role="player")
    other = make_user(db, role="player")
    r = client.post("/api/admin/sponsorships", json={"user_id": other.user_id},
                    headers=auth_headers(player))
    assert r.status_code == 403
    admin = _super_admin(db)
    r = client.post("/api/admin/sponsorships", json={"user_id": 99999},
                    headers=auth_headers(admin))
    assert r.status_code == 404


def test_revoke_keeps_record_for_audit(client, db):
    player = make_user(db, role="player")
    admin = _super_admin(db)
    client.post("/api/admin/sponsorships", json={"user_id": player.user_id},
                headers=auth_headers(admin))
    client.delete(f"/api/admin/sponsorships/{player.user_id}", headers=auth_headers(admin))
    row = db.query(Sponsorship).filter(Sponsorship.user_id == player.user_id).first()
    assert row is not None and row.revoked_at is not None, "撤销应保留记录，只置 revoked_at"


def test_snapshot_column_renamed_to_action_point(db):
    cols = {c["name"] for c in inspect(db.get_bind()).get_columns("snapshot")}
    assert "action_point" in cols
    assert "action" not in cols, "旧列名必须已改掉，避免两套命名"


def test_migration_renames_legacy_column(tmp_path):
    db_file = os.path.join(tmp_path, "legacy.db")
    eng = create_engine(f"sqlite:///{db_file}")
    con = sqlite3.connect(db_file)
    con.execute('CREATE TABLE "snapshot" (snapshot_id INTEGER PRIMARY KEY, "action" INTEGER)')
    con.commit(); con.close()

    renamed = _rename_legacy_columns(eng)
    assert renamed == ["snapshot.action→action_point"]
    cols = {c["name"] for c in inspect(eng).get_columns("snapshot")}
    assert "action_point" in cols and "action" not in cols
