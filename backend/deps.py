import hashlib

from fastapi import Depends, HTTPException, Request

from . import db

COOKIE_NAME = "session"


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def get_current_user(request: Request, conn=Depends(db.get_db)):
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(401, "未登录")
    row = conn.execute(
        "SELECT u.*, s.expires_at AS session_expires_at FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ?",
        (hash_token(token),),
    ).fetchone()
    if row is None or not row["is_active"] or row["session_expires_at"] <= db.now_iso():
        raise HTTPException(401, "未登录")
    return row


def require_admin(user=Depends(get_current_user)):
    if not user["is_admin"]:
        raise HTTPException(403, "需要管理员权限")
    return user
