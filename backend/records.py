from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from . import db, security
from .deps import get_current_user

router = APIRouter(prefix="/api")


class RecordBody(BaseModel):
    type: str
    amount: str | int | float
    category_id: int
    payment_method_id: int
    date: str
    merchant: str = ""
    note: str = ""
    tag_ids: list[int] = []


def _check(value_fn, value):
    try:
        return value_fn(value)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


def _serialize(row, tags):
    return {
        "id": row["id"],
        "type": row["type"],
        "amount_cents": row["amount_cents"],
        "amount": f"{Decimal(row['amount_cents']) / 100:.2f}",
        "category_id": row["category_id"],
        "category_name": row["category_name"],
        "payment_method_id": row["payment_method_id"],
        "payment_method_name": row["payment_method_name"],
        "date": row["date"],
        "merchant": row["merchant"],
        "note": row["note"],
        "tags": tags,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _attach_tags(conn, rows):
    ids = [r["id"] for r in rows]
    tag_map: dict[int, list[dict]] = {i: [] for i in ids}
    if ids:
        placeholders = ",".join("?" for _ in ids)
        tag_rows = conn.execute(
            f"""SELECT rt.record_id, t.id, t.name FROM record_tags rt
                JOIN tags t ON t.id = rt.tag_id
                WHERE rt.record_id IN ({placeholders}) ORDER BY t.id""",
            ids,
        ).fetchall()
        for tr in tag_rows:
            tag_map[tr["record_id"]].append({"id": tr["id"], "name": tr["name"]})
    return [_serialize(r, tag_map[r["id"]]) for r in rows]


def _select_sql(where: str) -> str:
    return f"""SELECT r.*, c.name AS category_name, p.name AS payment_method_name
               FROM records r
               JOIN categories c ON c.id = r.category_id
               JOIN payment_methods p ON p.id = r.payment_method_id
               WHERE {where}
               ORDER BY r.date DESC, r.created_at DESC, r.id DESC"""


def _get_record(conn, record_id: int, user_id: int):
    row = conn.execute(_select_sql("r.id = ? AND r.user_id = ?"), (record_id, user_id)).fetchone()
    if row is None:
        raise HTTPException(404, "记录不存在")
    return row


def _prepare(conn, user_id: int, body: RecordBody, existing=None):
    if body.type not in ("income", "expense"):
        raise HTTPException(400, "类型只能是 income 或 expense")
    amount_cents = _check(security.parse_amount, body.amount)
    date = _check(security.validate_date, body.date)
    merchant = _check(lambda v: security.validate_text(v, 100), body.merchant)
    note = _check(lambda v: security.validate_text(v, 500), body.note)

    category = conn.execute(
        "SELECT * FROM categories WHERE id = ? AND user_id = ?", (body.category_id, user_id)
    ).fetchone()
    if category is None:
        raise HTTPException(400, "费用类型不存在")
    if category["direction"] != body.type:
        raise HTTPException(400, "费用类型方向与记录类型不一致")
    if not category["is_active"] and (existing is None or existing["category_id"] != category["id"]):
        raise HTTPException(400, "费用类型已停用")

    method = conn.execute(
        "SELECT * FROM payment_methods WHERE id = ? AND user_id = ?",
        (body.payment_method_id, user_id),
    ).fetchone()
    if method is None:
        raise HTTPException(400, "支付方式不存在")
    if not method["is_active"] and (
        existing is None or existing["payment_method_id"] != method["id"]
    ):
        raise HTTPException(400, "支付方式已停用")

    existing_tag_ids = set()
    if existing is not None:
        existing_tag_ids = {
            r["tag_id"]
            for r in conn.execute(
                "SELECT tag_id FROM record_tags WHERE record_id = ?", (existing["id"],)
            ).fetchall()
        }
    tag_ids = list(dict.fromkeys(body.tag_ids))
    for tag_id in tag_ids:
        tag = conn.execute(
            "SELECT * FROM tags WHERE id = ? AND user_id = ?", (tag_id, user_id)
        ).fetchone()
        if tag is None:
            raise HTTPException(400, "标签不存在")
        if not tag["is_active"] and tag_id not in existing_tag_ids:
            raise HTTPException(400, "标签已停用")

    return {
        "type": body.type,
        "amount_cents": amount_cents,
        "category_id": body.category_id,
        "payment_method_id": body.payment_method_id,
        "date": date,
        "merchant": merchant,
        "note": note,
        "tag_ids": tag_ids,
    }


@router.get("/records")
def list_records(
    month: str | None = None,
    type: str | None = None,
    category_id: int | None = None,
    payment_method_id: int | None = None,
    tag_id: int | None = None,
    merchant: str | None = None,
    user=Depends(get_current_user),
    conn=Depends(db.get_db),
):
    where = ["r.user_id = ?"]
    params: list = [user["id"]]
    if month is not None:
        if not security.MONTH_RE.match(month):
            raise HTTPException(400, "月份格式应为 YYYY-MM")
        where.append("r.date LIKE ?")
        params.append(f"{month}-%")
    if type is not None:
        if type not in ("income", "expense"):
            raise HTTPException(400, "类型只能是 income 或 expense")
        where.append("r.type = ?")
        params.append(type)
    if category_id is not None:
        where.append("r.category_id = ?")
        params.append(category_id)
    if payment_method_id is not None:
        where.append("r.payment_method_id = ?")
        params.append(payment_method_id)
    if tag_id is not None:
        where.append(
            "EXISTS (SELECT 1 FROM record_tags rt WHERE rt.record_id = r.id AND rt.tag_id = ?)"
        )
        params.append(tag_id)
    if merchant:
        escaped = merchant.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        where.append("lower(r.merchant) LIKE lower(?) ESCAPE '\\'")
        params.append(f"%{escaped}%")
    rows = conn.execute(_select_sql(" AND ".join(where)), params).fetchall()
    return _attach_tags(conn, rows)


@router.get("/records/{record_id}")
def get_record(record_id: int, user=Depends(get_current_user), conn=Depends(db.get_db)):
    row = _get_record(conn, record_id, user["id"])
    return _attach_tags(conn, [row])[0]


@router.post("/records", status_code=201)
def create_record(body: RecordBody, user=Depends(get_current_user), conn=Depends(db.get_db)):
    data = _prepare(conn, user["id"], body)
    now = db.now_iso()
    cur = conn.execute(
        """INSERT INTO records
           (user_id, type, amount_cents, category_id, payment_method_id, date, merchant, note, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            user["id"],
            data["type"],
            data["amount_cents"],
            data["category_id"],
            data["payment_method_id"],
            data["date"],
            data["merchant"],
            data["note"],
            now,
            now,
        ),
    )
    record_id = cur.lastrowid
    conn.executemany(
        "INSERT INTO record_tags (record_id, tag_id) VALUES (?, ?)",
        [(record_id, tid) for tid in data["tag_ids"]],
    )
    conn.commit()
    return _attach_tags(conn, [_get_record(conn, record_id, user["id"])])[0]


@router.put("/records/{record_id}")
def update_record(
    record_id: int, body: RecordBody, user=Depends(get_current_user), conn=Depends(db.get_db)
):
    existing = conn.execute(
        "SELECT * FROM records WHERE id = ? AND user_id = ?", (record_id, user["id"])
    ).fetchone()
    if existing is None:
        raise HTTPException(404, "记录不存在")
    data = _prepare(conn, user["id"], body, existing=existing)
    conn.execute(
        """UPDATE records SET type = ?, amount_cents = ?, category_id = ?, payment_method_id = ?,
           date = ?, merchant = ?, note = ?, updated_at = ? WHERE id = ?""",
        (
            data["type"],
            data["amount_cents"],
            data["category_id"],
            data["payment_method_id"],
            data["date"],
            data["merchant"],
            data["note"],
            db.now_iso(),
            record_id,
        ),
    )
    conn.execute("DELETE FROM record_tags WHERE record_id = ?", (record_id,))
    conn.executemany(
        "INSERT INTO record_tags (record_id, tag_id) VALUES (?, ?)",
        [(record_id, tid) for tid in data["tag_ids"]],
    )
    conn.commit()
    return _attach_tags(conn, [_get_record(conn, record_id, user["id"])])[0]


@router.delete("/records/{record_id}")
def delete_record(record_id: int, user=Depends(get_current_user), conn=Depends(db.get_db)):
    existing = conn.execute(
        "SELECT id FROM records WHERE id = ? AND user_id = ?", (record_id, user["id"])
    ).fetchone()
    if existing is None:
        raise HTTPException(404, "记录不存在")
    conn.execute("DELETE FROM records WHERE id = ?", (record_id,))
    conn.commit()
    return {"ok": True}


@router.get("/merchants/suggestions")
def merchant_suggestions(user=Depends(get_current_user), conn=Depends(db.get_db)):
    rows = conn.execute(
        """SELECT DISTINCT merchant FROM records
           WHERE user_id = ? AND merchant != '' ORDER BY merchant LIMIT 50""",
        (user["id"],),
    ).fetchall()
    return [r["merchant"] for r in rows]
