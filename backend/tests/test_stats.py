from backend.tests.conftest import make_record


def _seed(admin_client):
    tag_home = admin_client.post("/api/tags", json={"name": "家庭"}).json()["id"]
    tag_reimburse = admin_client.post("/api/tags", json={"name": "报销"}).json()["id"]
    r_income = make_record(admin_client, type="income", amount="8000.00", category="工资", method="银行卡", date="2026-01-05")
    r_food1 = make_record(admin_client, amount="200.00", category="餐饮", method="微信", date="2026-01-10", tag_ids=[tag_home])
    r_trans = make_record(admin_client, amount="100.00", category="交通", method="现金", date="2026-01-11")
    r_food2 = make_record(
        admin_client, amount="150.00", category="餐饮", method="微信", date="2026-01-12",
        tag_ids=[tag_home, tag_reimburse],
    )
    r_feb = make_record(admin_client, amount="500.00", category="购物", method="支付宝", date="2026-02-03")
    return r_income, r_food1, r_trans, r_food2, r_feb


def test_monthly_stats(admin_client):
    r_income, r_food1, r_trans, r_food2, r_feb = _seed(admin_client)
    stats = admin_client.get("/api/stats/monthly", params={"month": "2026-01"}).json()
    assert stats["income_cents"] == 800000
    assert stats["expense_cents"] == 45000
    assert stats["balance_cents"] == 755000

    by_cat = {(c["direction"], c["name"]): c for c in stats["by_category"]}
    assert by_cat[("income", "工资")]["total_cents"] == 800000
    assert by_cat[("income", "工资")]["share"] == 100.0
    assert by_cat[("expense", "餐饮")]["total_cents"] == 35000
    assert by_cat[("expense", "餐饮")]["share"] == 77.8
    assert by_cat[("expense", "交通")]["total_cents"] == 10000
    assert by_cat[("expense", "交通")]["share"] == 22.2

    by_pm = {p["name"]: p for p in stats["by_payment_method"]}
    assert set(by_pm) == {"微信", "现金"}  # 银行卡只用于收入，不计入
    assert by_pm["微信"]["total_cents"] == 35000
    assert by_pm["微信"]["share"] == 77.8
    assert by_pm["现金"]["share"] == 22.2

    by_tag = {t["name"]: t for t in stats["by_tag"]}
    assert by_tag["家庭"]["total_cents"] == 35000
    assert by_tag["家庭"]["share"] == 77.8
    assert by_tag["报销"]["total_cents"] == 15000
    assert by_tag["报销"]["share"] == 33.3

    # 停用分类仍出现在统计中
    admin_client.patch(f"/api/categories/{r_food1['category_id']}", json={"is_active": False})
    stats2 = admin_client.get("/api/stats/monthly", params={"month": "2026-01"}).json()
    assert any(c["name"] == "餐饮" for c in stats2["by_category"])

    # 空月份
    empty = admin_client.get("/api/stats/monthly", params={"month": "2026-03"}).json()
    assert empty["income_cents"] == 0 and empty["expense_cents"] == 0 and empty["balance_cents"] == 0
    assert empty["by_category"] == [] and empty["by_payment_method"] == [] and empty["by_tag"] == []

    # 非法参数
    assert admin_client.get("/api/stats/monthly", params={"month": "2026-13"}).status_code == 400
    assert admin_client.get("/api/stats/monthly", params={"month": "abc"}).status_code == 400


def test_yearly_stats(admin_client):
    _seed(admin_client)
    stats = admin_client.get("/api/stats/yearly", params={"year": "2026"}).json()
    assert len(stats["months"]) == 12
    assert stats["months"][0] == {"month": "2026-01", "income_cents": 800000, "expense_cents": 45000}
    assert stats["months"][1] == {"month": "2026-02", "income_cents": 0, "expense_cents": 50000}
    assert stats["months"][11]["expense_cents"] == 0

    by_cat = {(c["direction"], c["name"]): c for c in stats["by_category"]}
    assert by_cat[("income", "工资")]["total_cents"] == 800000
    # 全年支出 95000: 购物 50000, 餐饮 35000, 交通 10000
    assert by_cat[("expense", "购物")]["total_cents"] == 50000
    assert by_cat[("expense", "购物")]["share"] == 52.6
    assert by_cat[("expense", "餐饮")]["share"] == 36.8
    assert by_cat[("expense", "交通")]["share"] == 10.5

    assert admin_client.get("/api/stats/yearly", params={"year": "abc"}).status_code == 400
    empty = admin_client.get("/api/stats/yearly", params={"year": "2025"}).json()
    assert all(m["income_cents"] == 0 and m["expense_cents"] == 0 for m in empty["months"])
    assert empty["by_category"] == []


def test_stats_isolated(admin_client, other_client):
    _seed(admin_client)
    stats = other_client.get("/api/stats/monthly", params={"month": "2026-01"}).json()
    assert stats["income_cents"] == 0 and stats["expense_cents"] == 0
    year = other_client.get("/api/stats/yearly", params={"year": "2026"}).json()
    assert all(m["expense_cents"] == 0 for m in year["months"])
