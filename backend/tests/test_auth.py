from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from backend import db
from backend.tests.conftest import make_record


def test_setup_status_and_first_register(client):
    assert client.get("/api/auth/setup-status").json() == {"needs_setup": True}
    r = client.post("/api/auth/register", json={"username": "admin", "password": "password123"})
    assert r.status_code == 201
    assert r.json()["is_admin"] is True
    assert client.get("/api/auth/setup-status").json() == {"needs_setup": False}
    r2 = client.post("/api/auth/register", json={"username": "other", "password": "password123"})
    assert r2.status_code == 403


def test_register_validation(client):
    assert (
        client.post("/api/auth/register", json={"username": "ab", "password": "password123"}).status_code
        == 400
    )
    assert (
        client.post("/api/auth/register", json={"username": "goodname", "password": "short"}).status_code
        == 400
    )
    assert client.get("/api/auth/setup-status").json() == {"needs_setup": True}


def test_login_logout_me(admin_client):
    admin_client.post("/api/auth/logout")
    assert admin_client.get("/api/auth/me").status_code == 401
    r = admin_client.post("/api/auth/login", json={"username": "admin", "password": "wrongpass1"})
    assert r.status_code == 401
    r = admin_client.post("/api/auth/login", json={"username": "nobody", "password": "password123"})
    assert r.status_code == 401
    r = admin_client.post("/api/auth/login", json={"username": "admin", "password": "password123"})
    assert r.status_code == 200
    me = admin_client.get("/api/auth/me").json()
    assert me["username"] == "admin"


def test_login_lockout(admin_client, app):
    admin_client.post("/api/auth/logout")
    for _ in range(4):
        r = admin_client.post("/api/auth/login", json={"username": "admin", "password": "wrongpass1"})
        assert r.status_code == 401
    r = admin_client.post("/api/auth/login", json={"username": "admin", "password": "wrongpass1"})
    assert r.status_code == 429
    r = admin_client.post("/api/auth/login", json={"username": "admin", "password": "password123"})
    assert r.status_code == 429

    # 锁定过期后可登录，计数清零
    conn = db.connect()
    past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    conn.execute("UPDATE login_attempts SET locked_until = ?", (past,))
    conn.commit()
    conn.close()
    r = admin_client.post("/api/auth/login", json={"username": "admin", "password": "password123"})
    assert r.status_code == 200


def test_cookie_flags_http_and_https(app):
    with TestClient(app, base_url="https://testserver") as c:
        r = c.post("/api/auth/register", json={"username": "admin", "password": "password123"})
        cookie = r.headers["set-cookie"]
        assert "HttpOnly" in cookie
        assert "SameSite=lax" in cookie
        assert "Secure" in cookie
    with TestClient(app) as c:
        r = c.post("/api/auth/login", json={"username": "admin", "password": "password123"})
        cookie = r.headers["set-cookie"]
        assert "HttpOnly" in cookie
        assert "Secure" not in cookie


def test_session_expiry(admin_client):
    conn = db.connect()
    past = (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat()
    conn.execute("UPDATE sessions SET expires_at = ?", (past,))
    conn.commit()
    conn.close()
    assert admin_client.get("/api/auth/me").status_code == 401


def test_admin_management(admin_client, app):
    r = admin_client.post(
        "/api/admin/users", json={"username": "alice", "password": "password123"}
    )
    assert r.status_code == 201
    alice_id = r.json()["id"]
    users = admin_client.get("/api/admin/users").json()
    assert all("password_hash" not in u for u in users)
    assert len(users) == 2

    with TestClient(app) as alice:
        assert alice.post("/api/auth/login", json={"username": "alice", "password": "password123"}).status_code == 200
        # 普通用户不能访问管理接口
        assert alice.get("/api/admin/users").status_code == 403
        assert (
            alice.post("/api/admin/users", json={"username": "bob", "password": "password123"}).status_code
            == 403
        )

        # 管理员重置密码后旧会话失效、旧密码失效
        assert (
            admin_client.post(
                f"/api/admin/users/{alice_id}/reset-password", json={"password": "newpassword1"}
            ).status_code
            == 200
        )
        assert alice.get("/api/auth/me").status_code == 401
        assert alice.post("/api/auth/login", json={"username": "alice", "password": "password123"}).status_code == 401
        assert alice.post("/api/auth/login", json={"username": "alice", "password": "newpassword1"}).status_code == 200

        # 停用后会话失效且无法登录
        assert admin_client.patch(f"/api/admin/users/{alice_id}", json={"is_active": False}).status_code == 200
        assert alice.get("/api/auth/me").status_code == 401
        assert alice.post("/api/auth/login", json={"username": "alice", "password": "newpassword1"}).status_code == 401

        # 重新启用后可登录
        assert admin_client.patch(f"/api/admin/users/{alice_id}", json={"is_active": True}).status_code == 200
        assert alice.post("/api/auth/login", json={"username": "alice", "password": "newpassword1"}).status_code == 200

    # 不能停用自己
    me = admin_client.get("/api/auth/me").json()
    assert admin_client.patch(f"/api/admin/users/{me['id']}", json={"is_active": False}).status_code == 400
    # 重名用户
    assert admin_client.post("/api/admin/users", json={"username": "alice", "password": "password123"}).status_code == 400


def test_data_isolation(admin_client, other_client):
    admin_record = make_record(admin_client, merchant="admin-shop")
    admin_cat = admin_client.get("/api/categories").json()[0]
    admin_pm = admin_client.get("/api/payment-methods").json()[0]
    admin_tag = admin_client.post("/api/tags", json={"name": "admin-tag"}).json()

    # 记录隔离
    assert other_client.get("/api/records").json() == []
    assert other_client.get(f"/api/records/{admin_record['id']}").status_code == 404
    assert (
        other_client.put(f"/api/records/{admin_record['id']}", json={
            "type": "expense", "amount": "1", "category_id": admin_cat["id"],
            "payment_method_id": admin_pm["id"], "date": "2026-01-01",
        }).status_code == 404
    )
    assert other_client.delete(f"/api/records/{admin_record['id']}").status_code == 404

    # 分类隔离
    assert other_client.patch(f"/api/categories/{admin_cat['id']}", json={"name": "hack"}).status_code == 404
    assert other_client.delete(f"/api/categories/{admin_cat['id']}").status_code == 404
    assert other_client.patch(f"/api/payment-methods/{admin_pm['id']}", json={"name": "hack"}).status_code == 404
    assert other_client.patch(f"/api/tags/{admin_tag['id']}", json={"name": "hack"}).status_code == 404

    # 不能引用他人分类创建记录
    r = other_client.post("/api/records", json={
        "type": "expense", "amount": "1", "category_id": admin_cat["id"],
        "payment_method_id": admin_pm["id"], "date": "2026-01-01",
    })
    assert r.status_code == 400
    # 不能给记录挂他人标签
    other_cat = other_client.get("/api/categories").json()[0]
    other_pm = other_client.get("/api/payment-methods").json()[0]
    r = other_client.post("/api/records", json={
        "type": other_cat["direction"], "amount": "1", "category_id": other_cat["id"],
        "payment_method_id": other_pm["id"], "date": "2026-01-01", "tag_ids": [admin_tag["id"]],
    })
    assert r.status_code == 400
