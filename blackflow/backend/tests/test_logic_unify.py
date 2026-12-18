"""逻辑统一：权益单源、拉黑详情、申诉恢复图片、删评幂等、回收站字段、配额。"""
import base64
import os

import config
import engine
from conftest import make_user, auth_headers
from models import Post, Comment, Notification, Sponsorship

PNG = ("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII=")


def _super(db):
    a = make_user(db, role="admin")
    a.is_super = 1
    db.commit(); db.refresh(a)
    return a


def test_pro_entitlement_single_source_and_endpoints_super_only(client, db):
    player = make_user(db, role="player", password="Passw0rd!")
    admin = make_user(db, role="admin", password="Passw0rd!")

    # 普通管理员不能通过任何赞助接口给自己人开通（两个入口统一 require_super）
    assert client.post("/api/admin/sponsorships", json={"user_id": player.user_id},
                       headers=auth_headers(admin)).status_code == 403
    assert client.post(f"/api/admin/users/{player.user_id}/sponsorship", json={},
                       headers=auth_headers(admin)).status_code == 403

    sup = _super(db)
    r = client.post("/api/admin/sponsorships", json={"user_id": player.user_id, "level": 1},
                    headers=auth_headers(sup))
    assert r.status_code == 201, r.text
    db.refresh(player)
    assert player.role == "player", "赞助不改写 role"
    assert db.query(Sponsorship).filter(Sponsorship.user_id == player.user_id,
                                        Sponsorship.revoked_at.is_(None)).count() == 1

    # 登录与 /auth/me 都返回 pro=True
    login = client.post("/api/auth/login", json={"nickname": player.nickname,
                                                "password": "Passw0rd!"}).json()
    assert login["pro"] is True and login["role"] == "player"
    me = client.get("/api/auth/me", headers=auth_headers(player)).json()
    assert me["pro"] is True and me["role"] == "player"

    # 管理员列表按 pro 筛选能筛到赞助者，summary 的 pro 计数包含他
    lst = client.get("/api/admin/users?role=pro&limit=100", headers=auth_headers(sup)).json()
    assert any(x["user_id"] == player.user_id for x in lst["items"])
    assert any(x["user_id"] == player.user_id and x["pro"] and x["sponsored"]
               for x in lst["items"])
    s = client.get("/api/admin/users/summary", headers=auth_headers(sup)).json()
    assert s["pro"] >= 1

    # 兑换码：写 sponsorship(source=pro_code)，不改 role
    code = client.post("/api/admin/users/pro-codes", json={"count": 1, "note": "t"},
                       headers=auth_headers(sup)).json()["codes"][0]
    other = make_user(db, role="player", password="Passw0rd!")
    r = client.post("/api/auth/upgrade", json={"code": code}, headers=auth_headers(other))
    assert r.status_code == 200 and r.json()["pro"] is True
    db.refresh(other)
    assert other.role == "player"
    sp = db.query(Sponsorship).filter(Sponsorship.user_id == other.user_id).first()
    assert sp is not None and sp.source == "pro_code"

    # 撤销后失去 pro（role 仍未被动过）
    assert client.delete(f"/api/admin/sponsorships/{player.user_id}",
                         headers=auth_headers(sup)).status_code == 200
    assert client.get("/api/auth/me", headers=auth_headers(player)).json()["pro"] is False
    db.refresh(player); assert player.role == "player"


def test_blocked_pair_blocks_post_detail_and_comment_count(client, db):
    a = make_user(db, role="player")
    b = make_user(db, role="player")
    c = make_user(db, role="player")
    pid = client.post("/api/community/posts", json={"content": "hi"},
                      headers=auth_headers(b)).json()["post_id"]
    client.post(f"/api/community/posts/{pid}/comments", json={"content": "b 的评论"},
                headers=auth_headers(b))
    client.post(f"/api/community/posts/{pid}/comments", json={"content": "c 的评论"},
                headers=auth_headers(c))

    # A 拉黑 B：列表隐藏、详情 404，评论数只算可见的 C
    client.post(f"/api/users/{b.user_id}/block", headers=auth_headers(a))
    lst = client.get("/api/community/posts", headers=auth_headers(a)).json()
    assert lst["total"] == 0
    assert client.get(f"/api/community/posts/{pid}", headers=auth_headers(a)).status_code == 404
    other_post = client.post("/api/community/posts", json={"content": "C 的帖子"},
                             headers=auth_headers(c)).json()["post_id"]
    client.post(f"/api/community/posts/{other_post}/comments", json={"content": "B 评论"},
                headers=auth_headers(b))
    client.post(f"/api/community/posts/{other_post}/comments", json={"content": "C 自评"},
                headers=auth_headers(c))
    got = client.get(f"/api/community/posts/{other_post}", headers=auth_headers(a)).json()
    assert got["comment_count"] == 1
    comments = client.get(f"/api/community/posts/{other_post}/comments",
                          headers=auth_headers(a)).json()
    assert [x["content"] for x in comments] == ["C 自评"]


def test_admin_delete_comment_idempotent_and_restore(client, db):
    u = make_user(db, role="player")
    admin = make_user(db, role="admin")
    pid = client.post("/api/community/posts", json={"content": "p"},
                      headers=auth_headers(u)).json()["post_id"]
    c1 = client.post(f"/api/community/posts/{pid}/comments", json={"content": "1"},
                     headers=auth_headers(u)).json()["comment_id"]
    client.post(f"/api/community/posts/{pid}/comments", json={"content": "2"},
                headers=auth_headers(u))
    assert db.get(Post, pid).comment_count == 2

    r1 = client.delete(f"/api/admin/social/comments/{c1}", headers=auth_headers(admin))
    r2 = client.delete(f"/api/admin/social/comments/{c1}", headers=auth_headers(admin))
    assert r1.status_code == 200 and r2.status_code == 200 and r2.json().get("already")
    db.expire_all()
    assert db.get(Post, pid).comment_count == 1, "重复删除不能重复扣评论数"

    # 管理端评论列表能看到已删除评论，恢复后计数回来
    lst = client.get(f"/api/admin/social/posts/{pid}/comments",
                     headers=auth_headers(admin)).json()
    assert next(x for x in lst if x["comment_id"] == c1)["deleted"] is True
    assert client.post(f"/api/community/comments/{c1}/restore",
                       headers=auth_headers(admin)).status_code == 200
    db.expire_all()
    assert db.get(Post, pid).comment_count == 2


def test_appeal_approve_restores_hidden_image_and_clears_state(client, db):
    u = make_user(db, role="player")
    admin = make_user(db, role="admin")
    sup = _super(db)
    data_url = "data:image/png;base64," + PNG
    p = client.post("/api/community/posts", json={"content": "带图帖", "image": data_url},
                    headers=auth_headers(u)).json()
    pid = p["post_id"]
    assert p["image_url"]

    # 管理员删帖：图片隐藏、comment_count 归零、回收站不返回坏图链接
    r = client.delete(f"/api/admin/social/posts/{pid}", headers=auth_headers(admin))
    assert r.status_code == 200
    db.expire_all()
    row = db.get(Post, pid)
    assert row.comment_count == 0
    assert client.get(p["image_url"]).status_code == 404
    deleted_list = client.get("/api/admin/social/posts?status=deleted",
                              headers=auth_headers(admin)).json()["items"]
    assert next(x for x in deleted_list if x["post_id"] == pid)["image_url"] is None

    # 作者申诉 → 超管通过：帖子 + 图片恢复，以后再删还能申诉
    assert client.post(f"/api/community/posts/{pid}/appeal",
                       json={"reason": "误删"}, headers=auth_headers(u)).status_code == 200
    r = client.post(f"/api/admin/social/appeals/{pid}/resolve", json={"approve": True},
                    headers=auth_headers(sup))
    assert r.status_code == 200
    db.expire_all()
    row = db.get(Post, pid)
    assert row.deleted_at is None and row.status == "published"
    assert row.appeal_status is None
    assert client.get(p["image_url"]).status_code == 200, "申诉通过后图片必须重新可见"

    # 再被管理员删一次：待申诉状态允许重新申诉（与回收站 can_appeal 一致）
    client.delete(f"/api/admin/social/posts/{pid}", headers=auth_headers(admin))
    trash = client.get("/api/community/trash?scope=mine", headers=auth_headers(u)).json()
    item = next(x for x in trash["posts"]["items"] if x["post_id"] == pid)
    assert item["can_appeal"] is True and item["deleted_by_self"] is False
    assert client.post(f"/api/community/posts/{pid}/appeal",
                       json={"reason": "再申诉"}, headers=auth_headers(u)).status_code == 200


def test_report_delete_notifies_author_and_zeroes_count(client, db):
    u = make_user(db, role="player")
    reporter = make_user(db, role="player")
    admin = make_user(db, role="admin")
    pid = client.post("/api/community/posts", json={"content": "违规内容"},
                      headers=auth_headers(u)).json()["post_id"]
    client.post(f"/api/community/posts/{pid}/comments", json={"content": "c"},
                headers=auth_headers(u))
    client.post(f"/api/community/posts/{pid}/report", json={"reason": "垃圾"},
                headers=auth_headers(reporter))
    r = client.post(f"/api/admin/social/reports/{pid}/resolve",
                    json={"action": "delete"}, headers=auth_headers(admin))
    assert r.status_code == 200
    db.expire_all()
    assert db.get(Post, pid).comment_count == 0
    n = db.query(Notification).filter(Notification.user_id == u.user_id,
                                      Notification.type == "post_removed").count()
    assert n == 1, "举报处理删除也要通知作者"


def test_trash_comment_fields(client, db):
    u = make_user(db, role="player")
    p = client.post("/api/community/posts", json={"content": "p"},
                    headers=auth_headers(u)).json()["post_id"]
    c_self = client.post(f"/api/community/posts/{p}/comments", json={"content": "self"},
                         headers=auth_headers(u)).json()["comment_id"]
    c_other = make_user(db, role="player", nickname="OtherCmt")
    c_admin = client.post(f"/api/community/posts/{p}/comments", json={"content": "admin del"},
                          headers=auth_headers(c_other)).json()["comment_id"]
    client.delete(f"/api/community/comments/{c_self}", headers=auth_headers(u))
    admin = make_user(db, role="admin")
    client.delete(f"/api/admin/social/comments/{c_admin}", headers=auth_headers(admin))
    tr = client.get("/api/community/trash?scope=mine", headers=auth_headers(u)).json()
    items = {x["comment_id"]: x for x in tr["comments"]["items"]}
    assert items[c_self]["deleted_by_self"] is True and items[c_self]["can_restore"] is True
    # 别人被管理员删的评论不在「我删除的」里；管理员 scope=all 能看到且可恢复
    adm = client.get("/api/community/trash?scope=all", headers=auth_headers(admin)).json()
    adm_items = {x["comment_id"]: x for x in adm["comments"]["items"]}
    assert adm_items[c_admin]["deleted_by_self"] is False
    assert adm_items[c_admin]["can_restore"] is True


def test_post_image_quota_enforced(client, db, monkeypatch):
    u = make_user(db, role="player")
    monkeypatch.setattr(config, "UPLOAD_QUOTA_MB", 0)
    r = client.post("/api/community/posts",
                    json={"content": "x", "image": "data:image/png;base64," + PNG},
                    headers=auth_headers(u))
    assert r.status_code == 413
    assert r.json()["detail"]["code"] == "QUOTA_EXCEEDED"


def test_engine_values_and_custom_weights_match_frontend():
    assert len(engine.NODE_VALUE) == 27, "后端引擎节点五维应与前端 27 种节点一致"
    assert engine.NODE_VALUE["险路小径"] == (0.55, 0.35, 0.25, 0.25, 0.60)
    assert engine.NODE_VALUE["林间空地"] == (0.05, 0.02, 0.00, 0.05, 0.05)
    c = engine.MODE_WEIGHTS["custom"]
    assert abs(sum(c) - 1.0) < 0.01 and c[0] == 0.20 and c[2] == 0.2273
