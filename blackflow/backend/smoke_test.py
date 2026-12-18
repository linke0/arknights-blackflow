"""核心链路冒烟：注册 → 登录 → 建局面 → 确认 → 导图 → 推荐 → 采纳。

用法：python smoke_test.py

这是**演示脚本**（无断言、有打印），正式回归在 `pytest tests/`。
每次运行使用随机昵称与临时局面，可在同一库上反复执行（修正 P-30）。
"""
import uuid

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def main():
    nick = f"冒烟{uuid.uuid4().hex[:6]}"
    password = "SmokePass123"

    print("=" * 62)
    print("黑流领航 · 核心链路冒烟（token 鉴权）")
    print("=" * 62)

    r = client.get("/api/health")
    print(f"✅ 1. /api/health → {r.json()}")

    r = client.post("/api/auth/register", json={"nickname": nick, "password": password})
    assert r.status_code == 200, r.text
    token = r.json()["token"]
    H = {"Authorization": f"Bearer {token}"}
    print(f"✅ 2. 注册 → user_id={r.json()['user_id']}, role={r.json()['role']}")

    r = client.post("/api/auth/login", json={"nickname": nick, "password": password})
    assert r.status_code == 200, r.text
    H = {"Authorization": f"Bearer {r.json()['token']}"}
    print("✅ 3. 登录 → 拿到令牌")

    r = client.post("/api/snapshots",
                    json={"theme_version": "沉沦者的黑流树海", "difficulty": 7,
                          "target_hp": 8, "hope": 6, "originium": 6, "action_point": 6},
                    headers=H)
    assert r.status_code == 201, r.text
    sid = r.json()["snapshot_id"]
    print(f"✅ 4. 保存局面 → snapshot_id={sid}, conf={r.json()['global_conf']}")

    r = client.post(f"/api/snapshots/{sid}/confirm", headers=H)
    assert r.status_code == 200, r.text
    print(f"✅ 5. 确认局面 → status={r.json()['status']}")

    graph = {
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
    r = client.post(f"/api/snapshots/{sid}/graph", json=graph, headers=H)
    assert r.status_code == 200, r.text
    print(f"✅ 6. 导入节点图 → nodes={r.json()['nodes']}, edges={r.json()['edges']}")

    r = client.post(f"/api/snapshots/{sid}/routes:recommend",
                    json={"mode": "safe_clear"}, headers=H)
    assert r.status_code == 200, r.text
    routes = r.json()
    print(f"✅ 7. 推荐路线 → {len(routes)} 条，首选 {len(routes[0]['steps'])} 步，score={routes[0]['score']}")
    print(f"     理由：{routes[0]['explanation'][:64]}")

    r = client.post(f"/api/routes/{routes[0]['route_id']}/choose?chosen=true", headers=H)
    assert r.status_code == 200, r.text
    print(f"✅ 8. 采纳路线 → status={r.json()['status']}")

    print("=" * 62)
    print("✅ 链路走通（注册 → 登录 → 建局面 → 确认 → 导图 → 推荐 → 采纳）")
    print("   正式回归请运行：pytest tests/ -q")
    print("=" * 62)


if __name__ == "__main__":
    main()
