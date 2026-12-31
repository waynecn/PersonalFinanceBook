from backend.tests.conftest import make_record


def test_default_templates(admin_client):
    cats = admin_client.get("/api/categories").json()
    expense = [c["name"] for c in cats if c["direction"] == "expense"]
    income = [c["name"] for c in cats if c["direction"] == "income"]
    assert expense == ["餐饮", "交通", "购物", "日用", "其他"]
    assert income == ["工资", "奖金", "其他"]
    pms = [p["name"] for p in admin_client.get("/api/payment-methods").json()]
    assert pms == ["现金", "微信", "支付宝", "银行卡"]
    assert admin_client.get("/api/tags").json() == []
    assert all(c["is_active"] for c in cats)


def test_category_crud(admin_client):
    r = admin_client.post("/api/categories", json={"name": "宠物", "direction": "expense"})
    assert r.status_code == 201
    cid = r.json()["id"]
    # 重名
    assert admin_client.post("/api/categories", json={"name": "宠物", "direction": "expense"}).status_code == 400
    # 同名但不同方向允许
    assert admin_client.post("/api/categories", json={"name": "宠物", "direction": "income"}).status_code == 201
    # 空名
    assert admin_client.post("/api/categories", json={"name": "  ", "direction": "expense"}).status_code == 400
    # 非法方向
    assert admin_client.post("/api/categories", json={"name": "x", "direction": "bad"}).status_code == 400
    # 改名
    r = admin_client.patch(f"/api/categories/{cid}", json={"name": "宠物用品"})
    assert r.status_code == 200 and r.json()["name"] == "宠物用品"
    # 改名为已有名称
    assert admin_client.patch(f"/api/categories/{cid}", json={"name": "餐饮"}).status_code == 400
    # 停用 / 启用
    r = admin_client.patch(f"/api/categories/{cid}", json={"is_active": False})
    assert r.json()["is_active"] is False
    r = admin_client.patch(f"/api/categories/{cid}", json={"is_active": True})
    assert r.json()["is_active"] is True
    # 未使用可删除
    assert admin_client.delete(f"/api/categories/{cid}").status_code == 200
    assert all(c["id"] != cid for c in admin_client.get("/api/categories").json())
    assert admin_client.delete(f"/api/categories/{cid}").status_code == 404


def test_payment_method_and_tag_crud(admin_client):
    r = admin_client.post("/api/payment-methods", json={"name": "花呗"})
    assert r.status_code == 201
    pid = r.json()["id"]
    assert admin_client.post("/api/payment-methods", json={"name": "花呗"}).status_code == 400
    assert admin_client.patch(f"/api/payment-methods/{pid}", json={"name": "蚂蚁花呗"}).status_code == 200
    assert admin_client.patch(f"/api/payment-methods/{pid}", json={"is_active": False}).json()["is_active"] is False
    assert admin_client.delete(f"/api/payment-methods/{pid}").status_code == 200

    r = admin_client.post("/api/tags", json={"name": "报销"})
    assert r.status_code == 201
    tid = r.json()["id"]
    assert admin_client.post("/api/tags", json={"name": "报销"}).status_code == 400
    assert admin_client.patch(f"/api/tags/{tid}", json={"name": "公司报销"}).json()["name"] == "公司报销"
    assert admin_client.patch(f"/api/tags/{tid}", json={"is_active": False}).json()["is_active"] is False
    assert admin_client.delete(f"/api/tags/{tid}").status_code == 200


def test_in_use_cannot_delete(admin_client):
    tag = admin_client.post("/api/tags", json={"name": "家庭"}).json()
    record = make_record(admin_client, tag_ids=[tag["id"]])
    cat_id = record["category_id"]
    pm_id = record["payment_method_id"]

    # 已被使用 -> 409
    assert admin_client.delete(f"/api/categories/{cat_id}").status_code == 409
    assert admin_client.delete(f"/api/payment-methods/{pm_id}").status_code == 409
    assert admin_client.delete(f"/api/tags/{tag['id']}").status_code == 409

    # 可以停用
    assert admin_client.patch(f"/api/categories/{cat_id}", json={"is_active": False}).status_code == 200
    assert admin_client.patch(f"/api/payment-methods/{pm_id}", json={"is_active": False}).status_code == 200
    assert admin_client.patch(f"/api/tags/{tag['id']}", json={"is_active": False}).status_code == 200

    # 停用后历史记录仍保留名称
    got = admin_client.get(f"/api/records/{record['id']}").json()
    assert got["category_name"] == record["category_name"]
    assert got["payment_method_name"] == record["payment_method_name"]
    assert got["tags"][0]["name"] == "家庭"

    # 停用项不能用于新记录
    other_pm = next(p for p in admin_client.get("/api/payment-methods").json() if p["is_active"])
    r = admin_client.post("/api/records", json={
        "type": record["type"], "amount": "5", "category_id": cat_id,
        "payment_method_id": other_pm["id"], "date": "2026-02-01",
    })
    assert r.status_code == 400
