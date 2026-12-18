"""安全回归：身份、越权、提权、上传（对应 C-01/C-02）。"""
import io

from conftest import make_user, auth_headers
from security import create_token, decode_token


def test_register_ignores_role_and_returns_token(client, db):
    r = client.post("/api/auth/register",
                    json={"nickname": "小明", "password": "Passw0rd!", "role": "admin"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["role"] == "player", "注册不得接受客户端传入的 role"
    assert body["token"], "注册应返回令牌"


def test_register_requires_password(client):
    r = client.post("/api/auth/register", json={"nickname": "无密码"})
    assert r.status_code == 422


def test_login_wrong_password_rejected(client, db):
    u = make_user(db, nickname="老张", password="RightPass1")
    assert client.post("/api/auth/login",
                       json={"nickname": "老张", "password": "WrongPass"}).status_code == 401
    ok = client.post("/api/auth/login", json={"nickname": "老张", "password": "RightPass1"})
    assert ok.status_code == 200 and ok.json()["token"]


def test_x_user_id_header_is_ignored(client, db):
    """伪造身份头不再生效（C-01）。"""
    victim = make_user(db, nickname="受害者")
    r = client.post("/api/snapshots",
                    json={"theme_version": "t", "target_hp": 8, "action_point": 3},
                    headers={"X-User-Id": str(victim.user_id)})
    assert r.status_code == 401, "仅凭 X-User-Id 不应通过鉴权"


def test_tampered_token_rejected(client, db):
    u = make_user(db)
    token = create_token(u.user_id)
    payload, sig = token.split(".")
    forged = f"{payload}.{sig[:-2]}aa"
    assert decode_token(forged) is None
    r = client.get("/api/me", headers={"Authorization": f"Bearer {forged}"})
    assert r.status_code == 401


def test_expired_token_rejected(client, db):
    u = make_user(db)
    token = create_token(u.user_id, ttl=-1)
    r = client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_guest_cannot_access_snapshot(client, db):
    u = make_user(db)
    sid = client.post("/api/snapshots", json={"theme_version": "t", "target_hp": 8, "action_point": 3},
                      headers=auth_headers(u)).json()["snapshot_id"]
    assert client.get(f"/api/snapshots/{sid}").status_code == 403


def test_other_user_cannot_read_snapshot(client, db):
    a, b = make_user(db), make_user(db)
    sid = client.post("/api/snapshots", json={"theme_version": "t", "target_hp": 8, "action_point": 3},
                      headers=auth_headers(a)).json()["snapshot_id"]
    assert client.get(f"/api/snapshots/{sid}", headers=auth_headers(b)).status_code == 403


def test_upload_requires_login(client):
    r = client.post("/api/images", files={"file": ("a.png", io.BytesIO(b"\x89PNG\r\n\x1a\nxx"), "image/png")})
    assert r.status_code == 401, "游客上传不应落库（B13）"


def test_upload_rejects_non_image(client, db):
    u = make_user(db)
    r = client.post("/api/images",
                    files={"file": ("evil.exe", io.BytesIO(b"MZ\x90\x00"), "application/octet-stream")},
                    headers=auth_headers(u))
    assert r.status_code == 415


def test_upload_sanitizes_filename(client, db, tmp_path):
    """路径穿越文件名不应逃出上传目录（C-02）。"""
    u = make_user(db)
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 32
    r = client.post("/api/images",
                    files={"file": ("../../evil.png", io.BytesIO(png), "image/png")},
                    headers=auth_headers(u))
    assert r.status_code == 201, r.text
    from models import ImageAsset
    row = db.query(ImageAsset).order_by(ImageAsset.image_asset_id.desc()).first()
    p = row.storage_path
    assert "/" not in p and ".." not in p and p.endswith(".png")


def test_non_admin_cannot_write_lexicon(client, db):
    u = make_user(db)
    r = client.post("/api/lexicon/operator", json={"name": "x"}, headers=auth_headers(u))
    assert r.status_code == 403
