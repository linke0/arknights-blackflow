"""局面状态机 / 路线出口 / 分享 / 软删除（对应 C-05/C-06/C-07、P-19/P-38/P-39）。"""
from conftest import make_user, auth_headers
from models import Snapshot, SnapshotStatus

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

FULL = {"theme_version": "黑流树海", "difficulty": 7, "target_hp": 8,
        "hope": 6, "originium": 6, "action_point": 6}


def _create(client, user, **over):
    payload = {**FULL, **over}
    r = client.post("/api/snapshots", json=payload, headers=auth_headers(user))
    assert r.status_code == 201, r.text
    return r.json()["snapshot_id"]


def test_create_sets_recognized_and_conf(client, db):
    u = make_user(db)
    r = client.post("/api/snapshots", json=FULL, headers=auth_headers(u))
    assert r.json()["status"] == "recognized"
    assert r.json()["global_conf"] == 1.0


def test_confirm_blocks_missing_field(client, db):
    u = make_user(db)
    sid = _create(client, u, hope=None)
    r = client.post(f"/api/snapshots/{sid}/confirm", headers=auth_headers(u))
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "CONFIRM_BLOCKED"


def test_confirm_blocks_low_confidence(client, db):
    u = make_user(db)
    sid = _create(client, u)
    snap = db.get(Snapshot, sid)
    snap.global_conf = 0.42
    db.commit()
    r = client.post(f"/api/snapshots/{sid}/confirm", headers=auth_headers(u))
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "LOW_CONFIDENCE"


def test_confirm_idempotent_and_status(client, db):
    u = make_user(db)
    sid = _create(client, u)
    for _ in range(2):
        r = client.post(f"/api/snapshots/{sid}/confirm", headers=auth_headers(u))
        assert r.status_code == 200 and r.json()["status"] == "confirmed"


def test_recommend_requires_confirmed(client, db):
    u = make_user(db)
    sid = _create(client, u)
    client.post(f"/api/snapshots/{sid}/graph", json=GRAPH, headers=auth_headers(u))
    r = client.post(f"/api/snapshots/{sid}/routes:recommend",
                    json={"mode": "safe_clear"}, headers=auth_headers(u))
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "SNAPSHOT_NOT_CONFIRMED"


def test_recommend_action_zero_returns_b02(client, db):
    u = make_user(db)
    sid = _create(client, u, action_point=0)
    client.post(f"/api/snapshots/{sid}/confirm", headers=auth_headers(u))
    client.post(f"/api/snapshots/{sid}/graph", json=GRAPH, headers=auth_headers(u))
    r = client.post(f"/api/snapshots/{sid}/routes:recommend",
                    json={"mode": "safe_clear"}, headers=auth_headers(u))
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "ACTION_EXHAUSTED"


def test_recommend_requires_current_node(client, db):
    u = make_user(db)
    sid = _create(client, u)
    client.post(f"/api/snapshots/{sid}/confirm", headers=auth_headers(u))
    g = {**GRAPH, "current_key": None}
    client.post(f"/api/snapshots/{sid}/graph", json=g, headers=auth_headers(u))
    r = client.post(f"/api/snapshots/{sid}/routes:recommend",
                    json={"mode": "safe_clear"}, headers=auth_headers(u))
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "NODE_NOT_SET"


def test_recommend_returns_steps(client, db):
    u = make_user(db)
    sid = _create(client, u)
    client.post(f"/api/snapshots/{sid}/confirm", headers=auth_headers(u))
    client.post(f"/api/snapshots/{sid}/graph", json=GRAPH, headers=auth_headers(u))
    r = client.post(f"/api/snapshots/{sid}/routes:recommend",
                    json={"mode": "safe_clear"}, headers=auth_headers(u))
    assert r.status_code == 200, r.text
    routes = r.json()
    assert routes and routes[0]["steps"], "路线必须返回步骤（P-19）"
    assert len(routes[0]["steps"]) >= 2
    cost = sum(s["action_point_cost"] for s in routes[0]["steps"])
    assert cost <= 6, "步骤消耗不得超过行动力预算"


def test_custom_weights_pro_only_and_effective(client, db):
    player = make_user(db, role="player")
    pro = make_user(db, role="pro")
    sid = _create(client, pro)
    client.post(f"/api/snapshots/{sid}/confirm", headers=auth_headers(pro))
    client.post(f"/api/snapshots/{sid}/graph", json=GRAPH, headers=auth_headers(pro))

    r = client.post(f"/api/snapshots/{sid}/routes:recommend",
                    json={"mode": "custom", "weights": '{"risk":0.9}'},
                    headers=auth_headers(player))
    assert r.status_code == 403, "普通玩家不得使用自定义权重"

    r1 = client.post(f"/api/snapshots/{sid}/routes:recommend",
                     json={"mode": "custom"}, headers=auth_headers(pro))
    r2 = client.post(f"/api/snapshots/{sid}/routes:recommend",
                     json={"mode": "custom", "weights": '{"risk":0.95,"cost":0.01}'},
                     headers=auth_headers(pro))
    assert r1.status_code == 200 and r2.status_code == 200
    assert [x["score"] for x in r1.json()] != [x["score"] for x in r2.json()], "自定义权重必须真正生效"


def test_share_view_and_edit(client, db):
    owner, viewer, editor = make_user(db), make_user(db), make_user(db)
    sid = _create(client, owner)

    client.post(f"/api/snapshots/{sid}/shares",
                json={"to_user_id": viewer.user_id, "permission": "view"},
                headers=auth_headers(owner))
    assert client.get(f"/api/snapshots/{sid}", headers=auth_headers(viewer)).status_code == 200
    r = client.patch(f"/api/snapshots/{sid}/fields", json={"hope": 3}, headers=auth_headers(viewer))
    assert r.status_code == 403 and r.json()["detail"]["code"] == "READ_ONLY_SHARE"

    client.post(f"/api/snapshots/{sid}/shares",
                json={"to_user_id": editor.user_id, "permission": "edit"},
                headers=auth_headers(owner))
    r = client.patch(f"/api/snapshots/{sid}/fields", json={"hope": 3}, headers=auth_headers(editor))
    assert r.status_code == 200 and r.json()["hope"] == 3


def test_share_rejects_self_and_non_owner(client, db):
    owner, other = make_user(db), make_user(db)
    sid = _create(client, owner)
    r = client.post(f"/api/snapshots/{sid}/shares",
                    json={"to_user_id": owner.user_id}, headers=auth_headers(owner))
    assert r.status_code == 400 and r.json()["detail"]["code"] == "SHARE_TO_SELF"
    r = client.post(f"/api/snapshots/{sid}/shares",
                    json={"to_user_id": owner.user_id}, headers=auth_headers(other))
    assert r.status_code == 403


def test_soft_delete(client, db):
    owner, other = make_user(db), make_user(db)
    sid = _create(client, owner)
    assert client.delete(f"/api/snapshots/{sid}", headers=auth_headers(other)).status_code == 403
    assert client.delete(f"/api/snapshots/{sid}", headers=auth_headers(owner)).status_code == 200
    assert client.get(f"/api/snapshots/{sid}", headers=auth_headers(owner)).status_code == 404
    # 历史列表不再出现
    lst = client.get("/api/me/snapshots", headers=auth_headers(owner)).json()
    assert all(x["snapshot_id"] != sid for x in lst["items"])


def test_graph_reimport_requires_force(client, db):
    u = make_user(db)
    sid = _create(client, u)
    client.post(f"/api/snapshots/{sid}/confirm", headers=auth_headers(u))
    client.post(f"/api/snapshots/{sid}/graph", json=GRAPH, headers=auth_headers(u))
    client.post(f"/api/snapshots/{sid}/routes:recommend",
                json={"mode": "safe_clear"}, headers=auth_headers(u))
    r = client.post(f"/api/snapshots/{sid}/graph", json=GRAPH, headers=auth_headers(u))
    assert r.status_code == 409 and r.json()["detail"]["code"] == "GRAPH_LOCKED"
    r = client.post(f"/api/snapshots/{sid}/graph?force=true", json=GRAPH, headers=auth_headers(u))
    assert r.status_code == 200


def test_edit_route_copies_steps(client, db):
    u = make_user(db)
    sid = _create(client, u)
    client.post(f"/api/snapshots/{sid}/confirm", headers=auth_headers(u))
    client.post(f"/api/snapshots/{sid}/graph", json=GRAPH, headers=auth_headers(u))
    routes = client.post(f"/api/snapshots/{sid}/routes:recommend",
                         json={"mode": "safe_clear"}, headers=auth_headers(u)).json()
    rid = routes[0]["route_id"]
    new = client.post(f"/api/routes/{rid}/edit", headers=auth_headers(u))
    assert new.status_code == 200
    assert new.json()["is_edited"] == 1 and new.json()["steps"], "改线必须带步骤"
