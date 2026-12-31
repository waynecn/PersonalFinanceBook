import sqlite3

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator

from . import db, security
from .deps import get_current_user

router = APIRouter(prefix="/api")

DEFAULT_CATEGORIES = [
    ("餐饮", "expense"),
    ("交通", "expense"),
    ("购物", "expense"),
    ("日用", "expense"),
    ("其他", "expense"),
    ("工资", "income"),
    ("奖金", "income"),
    ("其他", "income"),
]
DEFAULT_PAYMENT_METHODS = ["现金", "微信", "支付宝", "银行卡"]


def init_user_defaults(conn: sqlite3.Connection, user_id: int) -> None:
    conn.executemany(
        "INSERT INTO categories (user_id, name, direction) VALUES (?, ?, ?)",
        [(user_id, name, direction) for name, direction in DEFAULT_CATEGORIES],
    )
    conn.executemany(
        "INSERT INTO payment_methods (user_id, name) VALUES (?, ?)",
        [(user_id, name) for name in DEFAULT_PAYMENT_METHODS],
    )


def _check(value_fn, value):
    try:
        return value_fn(value)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


def _get_owned(conn, table: str, item_id: int, user_id: int):
    row = conn.execute(
        f"SELECT * FROM {table} WHERE id = ? AND user_id = ?", (item_id, user_id)
    ).fetchone()
    if row is None:
        raise HTTPException(404, "不存在")
    return row


def _is_used(conn, table: str, item_id: int) -> bool:
    if table == "categories":
        sql = "SELECT 1 FROM records WHERE category_id = ? LIMIT 1"
    elif table == "payment_methods":
        sql = "SELECT 1 FROM records WHERE payment_method_id = ? LIMIT 1"
    else:
        sql = "SELECT 1 FROM record_tags WHERE tag_id = ? LIMIT 1"
    return conn.execute(sql, (item_id,)).fetchone() is not None


def _item(row, include_direction=False):
    item = {"id": row["id"], "name": row["name"], "is_active": bool(row["is_active"])}
    if include_direction:
        item["direction"] = row["direction"]
    return item


# ---- 费用类型 ----


class CategoryBody(BaseModel):
    name: str
    direction: str

    @field_validator("name")
    @classmethod
    def _name(cls, v):
        return _check(security.validate_name, v)


class CategoryPatch(BaseModel):
    name: str | None = None
    is_active: bool | None = None


@router.get("/categories")
def list_categories(user=Depends(get_current_user), conn=Depends(db.get_db)):
    rows = conn.execute(
        "SELECT * FROM categories WHERE user_id = ? ORDER BY direction DESC, id", (user["id"],)
    ).fetchall()
    return [_item(r, True) for r in rows]


@router.post("/categories", status_code=201)
def create_category(body: CategoryBody, user=Depends(get_current_user), conn=Depends(db.get_db)):
    if body.direction not in ("income", "expense"):
        raise HTTPException(400, "方向只能是 income 或 expense")
    dup = conn.execute(
        "SELECT 1 FROM categories WHERE user_id = ? AND name = ? AND direction = ?",
        (user["id"], body.name, body.direction),
    ).fetchone()
    if dup:
        raise HTTPException(400, "同名费用类型已存在")
    cur = conn.execute(
        "INSERT INTO categories (user_id, name, direction) VALUES (?, ?, ?)",
        (user["id"], body.name, body.direction),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM categories WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _item(row, True)


@router.patch("/categories/{category_id}")
def update_category(
    category_id: int, body: CategoryPatch, user=Depends(get_current_user), conn=Depends(db.get_db)
):
    row = _get_owned(conn, "categories", category_id, user["id"])
    name = row["name"]
    active = row["is_active"]
    if body.name is not None:
        name = _check(security.validate_name, body.name)
        dup = conn.execute(
            "SELECT 1 FROM categories WHERE user_id = ? AND name = ? AND direction = ? AND id != ?",
            (user["id"], name, row["direction"], category_id),
        ).fetchone()
        if dup:
            raise HTTPException(400, "同名费用类型已存在")
    if body.is_active is not None:
        active = int(body.is_active)
    conn.execute(
        "UPDATE categories SET name = ?, is_active = ? WHERE id = ?", (name, active, category_id)
    )
    conn.commit()
    return _item(_get_owned(conn, "categories", category_id, user["id"]), True)


@router.delete("/categories/{category_id}")
def delete_category(category_id: int, user=Depends(get_current_user), conn=Depends(db.get_db)):
    _get_owned(conn, "categories", category_id, user["id"])
    if _is_used(conn, "categories", category_id):
        raise HTTPException(409, "该费用类型已被记录使用，只能停用")
    conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
    conn.commit()
    return {"ok": True}


# ---- 支付方式 ----


class NameBody(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def _name(cls, v):
        return _check(security.validate_name, v)


class NamePatch(BaseModel):
    name: str | None = None
    is_active: bool | None = None


@router.get("/payment-methods")
def list_payment_methods(user=Depends(get_current_user), conn=Depends(db.get_db)):
    rows = conn.execute(
        "SELECT * FROM payment_methods WHERE user_id = ? ORDER BY id", (user["id"],)
    ).fetchall()
    return [_item(r) for r in rows]


@router.post("/payment-methods", status_code=201)
def create_payment_method(body: NameBody, user=Depends(get_current_user), conn=Depends(db.get_db)):
    dup = conn.execute(
        "SELECT 1 FROM payment_methods WHERE user_id = ? AND name = ?", (user["id"], body.name)
    ).fetchone()
    if dup:
        raise HTTPException(400, "同名支付方式已存在")
    cur = conn.execute(
        "INSERT INTO payment_methods (user_id, name) VALUES (?, ?)", (user["id"], body.name)
    )
    conn.commit()
    row = conn.execute("SELECT * FROM payment_methods WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _item(row)


@router.patch("/payment-methods/{method_id}")
def update_payment_method(
    method_id: int, body: NamePatch, user=Depends(get_current_user), conn=Depends(db.get_db)
):
    row = _get_owned(conn, "payment_methods", method_id, user["id"])
    name = row["name"]
    active = row["is_active"]
    if body.name is not None:
        name = _check(security.validate_name, body.name)
        dup = conn.execute(
            "SELECT 1 FROM payment_methods WHERE user_id = ? AND name = ? AND id != ?",
            (user["id"], name, method_id),
        ).fetchone()
        if dup:
            raise HTTPException(400, "同名支付方式已存在")
    if body.is_active is not None:
        active = int(body.is_active)
    conn.execute(
        "UPDATE payment_methods SET name = ?, is_active = ? WHERE id = ?", (name, active, method_id)
    )
    conn.commit()
    return _item(_get_owned(conn, "payment_methods", method_id, user["id"]))


@router.delete("/payment-methods/{method_id}")
def delete_payment_method(method_id: int, user=Depends(get_current_user), conn=Depends(db.get_db)):
    _get_owned(conn, "payment_methods", method_id, user["id"])
    if _is_used(conn, "payment_methods", method_id):
        raise HTTPException(409, "该支付方式已被记录使用，只能停用")
    conn.execute("DELETE FROM payment_methods WHERE id = ?", (method_id,))
    conn.commit()
    return {"ok": True}


# ---- 标签 ----


@router.get("/tags")
def list_tags(user=Depends(get_current_user), conn=Depends(db.get_db)):
    rows = conn.execute("SELECT * FROM tags WHERE user_id = ? ORDER BY id", (user["id"],)).fetchall()
    return [_item(r) for r in rows]


@router.post("/tags", status_code=201)
def create_tag(body: NameBody, user=Depends(get_current_user), conn=Depends(db.get_db)):
    dup = conn.execute(
        "SELECT 1 FROM tags WHERE user_id = ? AND name = ?", (user["id"], body.name)
    ).fetchone()
    if dup:
        raise HTTPException(400, "同名标签已存在")
    cur = conn.execute("INSERT INTO tags (user_id, name) VALUES (?, ?)", (user["id"], body.name))
    conn.commit()
    row = conn.execute("SELECT * FROM tags WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _item(row)


@router.patch("/tags/{tag_id}")
def update_tag(tag_id: int, body: NamePatch, user=Depends(get_current_user), conn=Depends(db.get_db)):
    row = _get_owned(conn, "tags", tag_id, user["id"])
    name = row["name"]
    active = row["is_active"]
    if body.name is not None:
        name = _check(security.validate_name, body.name)
        dup = conn.execute(
            "SELECT 1 FROM tags WHERE user_id = ? AND name = ? AND id != ?",
            (user["id"], name, tag_id),
        ).fetchone()
        if dup:
            raise HTTPException(400, "同名标签已存在")
    if body.is_active is not None:
        active = int(body.is_active)
    conn.execute("UPDATE tags SET name = ?, is_active = ? WHERE id = ?", (name, active, tag_id))
    conn.commit()
    return _item(_get_owned(conn, "tags", tag_id, user["id"]))


@router.delete("/tags/{tag_id}")
def delete_tag(tag_id: int, user=Depends(get_current_user), conn=Depends(db.get_db)):
    _get_owned(conn, "tags", tag_id, user["id"])
    if _is_used(conn, "tags", tag_id):
        raise HTTPException(409, "该标签已被记录使用，只能停用")
    conn.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
    conn.commit()
    return {"ok": True}
