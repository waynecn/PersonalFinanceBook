from backend.tests.conftest import make_record, pick


def test_create_record_full_fields(admin_client):
    tag = admin_client.post("/api/tags", json={"name": "家庭"}).json()
    rec = make_record(
        admin_client,
        type="expense",
        amount="45.50",
        category="餐饮",
        method="微信",
        date="2026-01-15",
        merchant="楼下超市",
        note="午饭",
        tag_ids=[tag["id"]],
    )
    assert rec["amount_cents"] == 4550
    assert rec["amount"] == "45.50"
    assert rec["category_name"] == "餐饮"
    assert rec["payment_method_name"] == "微信"
    assert rec["merchant"] == "楼下超市"
    assert rec["note"] == "午饭"
    assert rec["tags"] == [{"id": tag["id"], "name": "家庭"}]
    got = admin_client.get(f"/api/records/{rec['id']}").json()
    assert got == rec

    income = make_record(admin_client, type="income", amount="8000", category="工资", method="银行卡", date="2026-01-05")
    assert income["amount_cents"] == 800000
    assert income["amount"] == "8000.00"


def test_amount_and_date_validation(admin_client):
    cat_id = pick(admin_client, "/api/categories", "餐饮", "expense")
    pm_id = pick(admin_client, "/api/payment-methods", "现金")
    base = {
        "type": "expense",
        "amount": "10.00",
        "category_id": cat_id,
        "payment_method_id": pm_id,
        "date": "2026-01-15",
    }
    for bad_amount in ["0", "-5", "1.005", "10000000", "abc", ""]:
        r = admin_client.post("/api/records", json={**base, "amount": bad_amount})
        assert r.status_code == 400, bad_amount
    for bad_date in ["2026-1-5", "2026-02-30", "abc", "2026/01/01"]:
        r = admin_client.post("/api/records", json={**base, "date": bad_date})
        assert r.status_code == 400, bad_date
    # 边界值允许
    r = admin_client.post("/api/records", json={**base, "amount": "9999999.99"})
    assert r.status_code == 201 and r.json()["amount_cents"] == 999999999
    # 方向不一致
    r = admin_client.post("/api/records", json={**base, "category_id": pick(admin_client, "/api/categories", "工资", "income")})
    assert r.status_code == 400
    # 不存在的分类
    r = admin_client.post("/api/records", json={**base, "category_id": 99999})
    assert r.status_code == 400
    # 已有记录校验失败
    assert admin_client.get("/api/records").json() != []


def test_update_and_delete_record(admin_client):
    tag = admin_client.post("/api/tags", json={"name": "临时"}).json()
    rec = make_record(admin_client, tag_ids=[tag["id"]], merchant="旧商家")
    cat_id = pick(admin_client, "/api/categories", "交通", "expense")
    pm_id = pick(admin_client, "/api/payment-methods", "支付宝")
    r = admin_client.put(
        f"/api/records/{rec['id']}",
        json={
            "type": "expense",
            "amount": "12.34",
            "category_id": cat_id,
            "payment_method_id": pm_id,
            "date": "2026-01-20",
            "merchant": "新商家",
            "note": "改过",
            "tag_ids": [],
        },
    )
    assert r.status_code == 200
    updated = r.json()
    assert updated["amount_cents"] == 1234
    assert updated["category_name"] == "交通"
    assert updated["payment_method_name"] == "支付宝"
    assert updated["merchant"] == "新商家"
    assert updated["tags"] == []

    # 标签不再被引用，可删除
    assert admin_client.delete(f"/api/tags/{tag['id']}").status_code == 200
    assert admin_client.delete(f"/api/records/{rec['id']}").status_code == 200
    assert admin_client.get(f"/api/records/{rec['id']}").status_code == 404
    assert admin_client.get("/api/records").json() == []


def test_can_keep_inactive_reference_on_update(admin_client):
    rec = make_record(admin_client, category="交通")
    admin_client.patch(f"/api/categories/{rec['category_id']}", json={"is_active": False})
    r = admin_client.put(
        f"/api/records/{rec['id']}",
        json={
            "type": "expense",
            "amount": "20.00",
            "category_id": rec["category_id"],
            "payment_method_id": rec["payment_method_id"],
            "date": rec["date"],
        },
    )
    assert r.status_code == 200
    assert r.json()["category_name"] == "交通"


def test_filters_and_merchants(admin_client):
    tag_home = admin_client.post("/api/tags", json={"name": "家庭"}).json()["id"]
    tag_work = admin_client.post("/api/tags", json={"name": "工作"}).json()["id"]
    r1 = make_record(admin_client, amount="20.00", date="2026-01-10", merchant="WalMart 超市", tag_ids=[tag_home])
    r2 = make_record(admin_client, amount="30.00", category="交通", method="微信", date="2026-01-15", merchant="地铁", tag_ids=[tag_work])
    r3 = make_record(admin_client, type="income", amount="500.00", category="工资", method="银行卡", date="2026-01-20", merchant="公司")
    r4 = make_record(admin_client, amount="99.00", date="2026-02-01", merchant="WalMart 超市")

    assert [r["id"] for r in admin_client.get("/api/records", params={"month": "2026-01"}).json()] == [
        r3["id"], r2["id"], r1["id"]
    ]
    assert [r["id"] for r in admin_client.get("/api/records", params={"month": "2026-02"}).json()] == [r4["id"]]
    assert len(admin_client.get("/api/records", params={"type": "income"}).json()) == 1
    assert len(admin_client.get("/api/records", params={"category_id": r2["category_id"]}).json()) == 1
    assert len(admin_client.get("/api/records", params={"payment_method_id": r2["payment_method_id"]}).json()) == 1
    assert len(admin_client.get("/api/records", params={"tag_id": tag_home}).json()) == 1
    # 商家不区分大小写 + 组合条件
    res = admin_client.get(
        "/api/records", params={"month": "2026-02", "merchant": "walmart"}
    ).json()
    assert [r["id"] for r in res] == [r4["id"]]
    res = admin_client.get(
        "/api/records", params={"month": "2026-01", "merchant": "walmart", "tag_id": tag_home}
    ).json()
    assert [r["id"] for r in res] == [r1["id"]]
    # 通配符按字面匹配
    assert admin_client.get("/api/records", params={"merchant": "%"}).json() == []
    # 非法月份
    assert admin_client.get("/api/records", params={"month": "2026-13"}).status_code == 400

    assert admin_client.get("/api/merchants/suggestions").json() == sorted(["WalMart 超市", "地铁", "公司"])
    admin_client.delete(f"/api/records/{r4['id']}")
    assert admin_client.get("/api/merchants/suggestions").json() == sorted(["WalMart 超市", "地铁", "公司"])
