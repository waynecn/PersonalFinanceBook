from fastapi import APIRouter, Depends, HTTPException

from . import db, security
from .deps import get_current_user

router = APIRouter(prefix="/api")


def _share(total: int, denominator: int) -> float:
    if not denominator:
        return 0
    return round(total / denominator * 100, 1)


def _by_category(conn, user_id: int, date_like: str, direction_totals: dict):
    rows = conn.execute(
        """SELECT c.id, c.name, c.direction, SUM(r.amount_cents) AS total
           FROM records r JOIN categories c ON c.id = r.category_id
           WHERE r.user_id = ? AND r.date LIKE ?
           GROUP BY c.id, c.name, c.direction
           ORDER BY total DESC""",
        (user_id, date_like),
    ).fetchall()
    return [
        {
            "category_id": r["id"],
            "name": r["name"],
            "direction": r["direction"],
            "total_cents": r["total"],
            "share": _share(r["total"], direction_totals.get(r["direction"], 0)),
        }
        for r in rows
    ]


@router.get("/stats/monthly")
def monthly_stats(month: str, user=Depends(get_current_user), conn=Depends(db.get_db)):
    if not security.MONTH_RE.match(month):
        raise HTTPException(400, "月份格式应为 YYYY-MM")
    date_like = f"{month}-%"
    rows = conn.execute(
        "SELECT type, amount_cents FROM records WHERE user_id = ? AND date LIKE ?",
        (user["id"], date_like),
    ).fetchall()
    income = sum(r["amount_cents"] for r in rows if r["type"] == "income")
    expense = sum(r["amount_cents"] for r in rows if r["type"] == "expense")
    direction_totals = {"income": income, "expense": expense}

    methods = conn.execute(
        """SELECT p.id, p.name, SUM(r.amount_cents) AS total
           FROM records r JOIN payment_methods p ON p.id = r.payment_method_id
           WHERE r.user_id = ? AND r.date LIKE ? AND r.type = 'expense'
           GROUP BY p.id, p.name ORDER BY total DESC""",
        (user["id"], date_like),
    ).fetchall()
    by_payment_method = [
        {
            "payment_method_id": r["id"],
            "name": r["name"],
            "total_cents": r["total"],
            "share": _share(r["total"], expense),
        }
        for r in methods
    ]

    tag_rows = conn.execute(
        """SELECT t.id, t.name, SUM(r.amount_cents) AS total
           FROM records r
           JOIN record_tags rt ON rt.record_id = r.id
           JOIN tags t ON t.id = rt.tag_id
           WHERE r.user_id = ? AND r.date LIKE ? AND r.type = 'expense'
           GROUP BY t.id, t.name ORDER BY total DESC""",
        (user["id"], date_like),
    ).fetchall()
    by_tag = [
        {
            "tag_id": r["id"],
            "name": r["name"],
            "total_cents": r["total"],
            "share": _share(r["total"], expense),
        }
        for r in tag_rows
    ]

    return {
        "month": month,
        "income_cents": income,
        "expense_cents": expense,
        "balance_cents": income - expense,
        "by_category": _by_category(conn, user["id"], date_like, direction_totals),
        "by_payment_method": by_payment_method,
        "by_tag": by_tag,
    }


@router.get("/stats/yearly")
def yearly_stats(year: str, user=Depends(get_current_user), conn=Depends(db.get_db)):
    if not security.YEAR_RE.match(year):
        raise HTTPException(400, "年份格式应为 YYYY")
    date_like = f"{year}-%"
    rows = conn.execute(
        """SELECT substr(date, 1, 7) AS ym, type, SUM(amount_cents) AS total
           FROM records WHERE user_id = ? AND date LIKE ?
           GROUP BY ym, type""",
        (user["id"], date_like),
    ).fetchall()
    month_map: dict[str, dict] = {}
    for r in rows:
        entry = month_map.setdefault(r["ym"], {"income": 0, "expense": 0})
        entry[r["type"]] = r["total"]
    months = []
    for m in range(1, 13):
        ym = f"{year}-{m:02d}"
        entry = month_map.get(ym, {"income": 0, "expense": 0})
        months.append(
            {"month": ym, "income_cents": entry["income"], "expense_cents": entry["expense"]}
        )
    year_income = sum(m["income_cents"] for m in months)
    year_expense = sum(m["expense_cents"] for m in months)
    direction_totals = {"income": year_income, "expense": year_expense}
    return {
        "year": year,
        "months": months,
        "by_category": _by_category(conn, user["id"], date_like, direction_totals),
    }
