import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import db  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    from backend.app import create_app

    return create_app()


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def admin_client(client):
    r = client.post("/api/auth/register", json={"username": "admin", "password": "password123"})
    assert r.status_code == 201
    return client


@pytest.fixture
def other_client(app, admin_client):
    r = admin_client.post(
        "/api/admin/users", json={"username": "alice", "password": "password123"}
    )
    assert r.status_code == 201
    with TestClient(app) as c:
        r = c.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        assert r.status_code == 200
        yield c


def pick(client, path, name, direction=None):
    items = client.get(path).json()
    for item in items:
        if item["name"] == name and (direction is None or item.get("direction") == direction):
            return item["id"]
    raise AssertionError(f"{name} not found in {path}")


def make_record(client, **overrides):
    cats = client.get("/api/categories").json()
    pms = client.get("/api/payment-methods").json()
    rec_type = overrides.pop("type", "expense")
    cat_name = overrides.pop("category", "餐饮" if rec_type == "expense" else "工资")
    pm_name = overrides.pop("method", "现金")
    payload = {
        "type": rec_type,
        "amount": "10.00",
        "category_id": pick(client, "/api/categories", cat_name, rec_type),
        "payment_method_id": pick(client, "/api/payment-methods", pm_name),
        "date": "2026-01-15",
        "merchant": "",
        "note": "",
        "tag_ids": [],
    }
    payload.update(overrides)
    r = client.post("/api/records", json=payload)
    assert r.status_code == 201, r.text
    return r.json()
