import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from . import db, security, taxonomy
from .deps import COOKIE_NAME, get_current_user, hash_token, require_admin

router = APIRouter(prefix="/api")

SESSION_DAYS = 30
LOCK_THRESHOLD = 5
LOCK_MINUTES = 15


def _check(value_fn, value):
    try:
        return value_fn(value)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


def _user_out(row):
    return {
        "id": row["id"],
        "username": row["username"],
        "is_admin": bool(row["is_admin"]),
    }


def _create_session(conn: sqlite3.Connection, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires_at = (datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).isoformat()
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
        (hash_token(token), user_id, expires_at),
    )
    return token


def _set_cookie(response: Response, request: Request, token: str) -> None:
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=SESSION_DAYS * 24 * 3600,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
        path="/",
    )


class Credentials(BaseModel):
    username: str
    password: str


class NewUser(Credentials):
    is_admin: bool = False


class PasswordBody(BaseModel):
    password: str


class ActiveBody(BaseModel):
    is_active: bool


@router.get("/auth/setup-status")
def setup_status(conn=Depends(db.get_db)):
    count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    return {"needs_setup": count == 0}


@router.post("/auth/register", status_code=201)
def register(request: Request, response: Response, body: Credentials, conn=Depends(db.get_db)):
    count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if count > 0:
        raise HTTPException(403, "已关闭公开注册")
    username = _check(security.validate_username, body.username)
    password = _check(security.validate_password, body.password)
    cur = conn.execute(
        "INSERT INTO users (username, password_hash, is_admin, is_active, created_at) VALUES (?, ?, 1, 1, ?)",
        (username, security.hash_password(password), db.now_iso()),
    )
    user_id = cur.lastrowid
    taxonomy.init_user_defaults(conn, user_id)
    token = _create_session(conn, user_id)
    conn.commit()
    _set_cookie(response, request, token)
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _user_out(row)


@router.post("/auth/login")
def login(request: Request, response: Response, body: Credentials, conn=Depends(db.get_db)):
    now = datetime.now(timezone.utc).isoformat()
    attempt = conn.execute(
        "SELECT * FROM login_attempts WHERE username = ?", (body.username,)
    ).fetchone()
    if attempt and attempt["locked_until"] and attempt["locked_until"] > now:
        raise HTTPException(429, "登录失败次数过多，请稍后再试")

    user = conn.execute("SELECT * FROM users WHERE username = ?", (body.username,)).fetchone()
    ok = (
        user is not None
        and bool(user["is_active"])
        and security.verify_password(body.password, user["password_hash"])
    )
    if not ok:
        fails = 0
        if attempt is not None:
            lock_expired = attempt["locked_until"] is not None and attempt["locked_until"] <= now
            fails = 0 if lock_expired else attempt["fail_count"]
        fails += 1
        locked_until = (
            (datetime.now(timezone.utc) + timedelta(minutes=LOCK_MINUTES)).isoformat()
            if fails >= LOCK_THRESHOLD
            else None
        )
        conn.execute(
            """INSERT INTO login_attempts (username, fail_count, locked_until) VALUES (?, ?, ?)
               ON CONFLICT(username) DO UPDATE SET fail_count = excluded.fail_count,
               locked_until = excluded.locked_until""",
            (body.username, fails, locked_until),
        )
        conn.commit()
        if locked_until:
            raise HTTPException(429, "登录失败次数过多，请 15 分钟后再试")
        raise HTTPException(401, "用户名或密码错误")

    conn.execute("DELETE FROM login_attempts WHERE username = ?", (body.username,))
    token = _create_session(conn, user["id"])
    conn.commit()
    _set_cookie(response, request, token)
    return _user_out(user)


@router.post("/auth/logout")
def logout(request: Request, response: Response, conn=Depends(db.get_db)):
    token = request.cookies.get(COOKIE_NAME)
    if token:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_token(token),))
        conn.commit()
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/auth/me")
def me(user=Depends(get_current_user)):
    return _user_out(user)


# ---- 管理员账号管理 ----


def _admin_user_out(row):
    return {
        "id": row["id"],
        "username": row["username"],
        "is_admin": bool(row["is_admin"]),
        "is_active": bool(row["is_active"]),
        "created_at": row["created_at"],
    }


@router.get("/admin/users")
def list_users(admin=Depends(require_admin), conn=Depends(db.get_db)):
    rows = conn.execute("SELECT * FROM users ORDER BY id").fetchall()
    return [_admin_user_out(r) for r in rows]


@router.post("/admin/users", status_code=201)
def create_user(body: NewUser, admin=Depends(require_admin), conn=Depends(db.get_db)):
    username = _check(security.validate_username, body.username)
    password = _check(security.validate_password, body.password)
    dup = conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone()
    if dup:
        raise HTTPException(400, "用户名已存在")
    cur = conn.execute(
        "INSERT INTO users (username, password_hash, is_admin, is_active, created_at) VALUES (?, ?, ?, 1, ?)",
        (username, security.hash_password(password), int(body.is_admin), db.now_iso()),
    )
    user_id = cur.lastrowid
    taxonomy.init_user_defaults(conn, user_id)
    conn.commit()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _admin_user_out(row)


@router.patch("/admin/users/{user_id}")
def set_user_active(
    user_id: int, body: ActiveBody, admin=Depends(require_admin), conn=Depends(db.get_db)
):
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "用户不存在")
    if user_id == admin["id"] and not body.is_active:
        raise HTTPException(400, "不能停用自己")
    conn.execute("UPDATE users SET is_active = ? WHERE id = ?", (int(body.is_active), user_id))
    if not body.is_active:
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
    conn.commit()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _admin_user_out(row)


@router.post("/admin/users/{user_id}/reset-password")
def reset_password(
    user_id: int, body: PasswordBody, admin=Depends(require_admin), conn=Depends(db.get_db)
):
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "用户不存在")
    password = _check(security.validate_password, body.password)
    conn.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        (security.hash_password(password), user_id),
    )
    conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
    conn.commit()
    return {"ok": True}
