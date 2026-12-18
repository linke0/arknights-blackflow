"""引擎行为 / 对局 / 模型版本 / 词条与纠错（覆盖 C-06/C-13 与 P-20 相关接口）。"""
from conftest import make_user, auth_headers
from models import Node, NodeEdge, Snapshot, SnapshotStatus, Correction, CorrectionStatus, AdminAuditLog

GRAPH = {
    "nodes": [
        {"key": "a", "node_type": "安全屋", "state": "explored"},
        {"key": "b", "node_type": "作战"},
        {"key": "c", "node_type": "补给品"},
        {"key": "d", "node_type": "险路尽头"},
    ],
    "edges": [
        {"from_key": "a", "to_key": "b"},
        {"from_key": "a", "to_key": "c"},
        {"from_key": "b", "to_key": "d"},
        {"from_key": "c", "to_key": "d"},
    ],
    "current_key": "a",
}


def _ready(client, db, action_point=6, role="player"):
    u = make_user(db, role=role)
    sid = client.post("/api/snapshots", json={"theme_version": "t", "target_hp": 8,
                                              "hope": 6, "originium": 6, "action_point": action_point},
                      headers=auth_headers(u)).json()["snapshot_id"]
    client.post(f"/api/snapshots/{sid}/confirm", headers=auth_headers(u))
    client.post(f"/api/snapshots/{sid}/graph", json=GRAPH, headers=auth_headers(u))
    return u, sid


def test_path_uses_real_edges_and_budget(client, db):
    u, sid = _ready(client, db, action_point=2)
    routes = client.post(f"/api/snapshots/{sid}/routes:recommend",
                         json={"mode": "safe_clear"}, headers=auth_headers(u)).json()
    assert routes
    steps = routes[0]["steps"]
    assert sum(s["action_point_cost"] for s in steps) <= 2

    ids = [s["node_id"] for s in steps]
    edges = {(e.from_node_id, e.to_node_id) for e in db.query(NodeEdge).filter(NodeEdge.snapshot_id == sid)}
    assert all((x, y) in edges for x, y in zip(ids, ids[1:])), "每一步必须是真实存在的边"


def test_mode_weights_change_ranking(client, db):
    u, sid = _ready(client, db, action_point=6, role="pro")
    a = client.post(f"/api/snapshots/{sid}/routes:recommend",
                    json={"mode": "safe_clear"}, headers=auth_headers(u)).json()
    b = client.post(f"/api/snapshots/{sid}/routes:recommend",
                    json={"mode": "speedrun"}, headers=auth_headers(u)).json()
    assert [x["score"] for x in a] != [x["score"] for x in b]


def test_run_flow_and_idempotent_settle(client, db):
    u, sid = _ready(client, db)
    run_id = client.post("/api/runs", headers=auth_headers(u)).json()["run_id"]
    r1 = client.post(f"/api/runs/{run_id}/snapshots?snapshot_id={sid}", headers=auth_headers(u))
    r2 = client.post(f"/api/runs/{run_id}/snapshots?snapshot_id={sid}", headers=auth_headers(u))
    assert r1.json()["order_seq"] == r2.json()["order_seq"] == 1

    s1 = client.post(f"/api/runs/{run_id}/settle?outcome_layer=3&outcome_score=120",
                     headers=auth_headers(u))
    s2 = client.post(f"/api/runs/{run_id}/settle?outcome_layer=3&outcome_score=120",
                     headers=auth_headers(u))
    assert s1.json()["status"] == "settled" and s2.json().get("idempotent") is True


def test_model_version_admin_only_and_single_active(client, db):
    player = make_user(db, role="player")
    admin = make_user(db, role="admin")
    assert client.post("/api/admin/model-versions", json={"name": "v1"},
                       headers=auth_headers(player)).status_code == 403

    r = client.post("/api/admin/model-versions",
                    json={"name": "v1", "kind": "recognition", "gray_ratio": 0.1, "is_active": 1},
                    headers=auth_headers(admin))
    assert r.status_code == 201
    r = client.post("/api/admin/model-versions",
                    json={"name": "v2", "kind": "recognition", "gray_ratio": 0.2, "is_active": 1},
                    headers=auth_headers(admin))
    assert r.status_code == 201
    items = client.get("/api/admin/model-versions", headers=auth_headers(admin)).json()
    assert [x["is_active"] for x in items if x["kind"] == "recognition"].count(1) == 1

    bad = client.post("/api/admin/model-versions", json={"name": "v3", "gray_ratio": 1.5},
                      headers=auth_headers(admin))
    assert bad.status_code == 422


def test_lexicon_rejects_unknown_field_and_writes_audit(client, db):
    admin = make_user(db, role="admin")
    r = client.post("/api/lexicon/operator", json={"name": "x", "hack": 1},
                    headers=auth_headers(admin))
    assert r.status_code == 400 and r.json()["detail"]["code"] == "UNKNOWN_FIELD"
    r = client.post("/api/lexicon/operator", json={"name": "测试干员", "profession": "近卫"},
                    headers=auth_headers(admin))
    assert r.status_code == 201
    assert db.query(AdminAuditLog).count() >= 1


def test_correction_list_filters_by_enum(client, db):
    admin = make_user(db, role="admin")
    u, sid = _ready(client, db)
    c = Correction(snapshot_id=sid, field_path="hope", old_value="6", new_value="5",
                   status=CorrectionStatus.PENDING)
    db.add(c); db.commit()

    assert client.get("/api/corrections?status=pending",
                      headers=auth_headers(admin)).json(), "pending 过滤必须能查到记录"
    assert client.get("/api/corrections?status=bogus",
                      headers=auth_headers(admin)).status_code == 400

    r = client.post(f"/api/corrections/{c.correction_id}/review", json={"approve": True},
                    headers=auth_headers(admin))
    assert r.status_code == 200
    db.refresh(c)
    assert c.review_time is not None, "审核必须留时间"
