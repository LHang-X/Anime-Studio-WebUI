# -*- coding: utf-8 -*-
"""Password hashing and DB-backed session authentication."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, Request

from . import config, db

COOKIE_NAME = "studio_session"
ROLES = ("admin", "artist", "viewer")


def hash_password(password: str, iterations: int = 260000) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return "pbkdf2$%d$%s$%s" % (iterations, salt.hex(), digest.hex())


def verify_password(password: str, stored: str) -> bool:
    try:
        _algo, it, salt_hex, hash_hex = stored.split("$")
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(it))
        return hmac.compare_digest(digest.hex(), hash_hex)
    except Exception:
        return False


def create_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    expires = (datetime.now(timezone.utc) + timedelta(days=config.SESSION_DAYS)).isoformat()
    with db.connect() as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at < ?", (db.now_iso(),))
        conn.execute("INSERT INTO sessions(token_hash, user_id, expires_at) VALUES(?,?,?)", (token_hash, user_id, expires))
        conn.commit()
    return token


def delete_session(token: str) -> None:
    if not token:
        return
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    with db.connect() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash,))
        conn.commit()


def user_from_token(token: str) -> Optional[dict]:
    if not token:
        return None
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    with db.connect() as conn:
        row = conn.execute(
            "SELECT u.id, u.username, u.role, u.active, u.created_at, s.expires_at"
            " FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=?",
            (token_hash,),
        ).fetchone()
        if not row:
            return None
        if not row["active"]:
            conn.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash,))
            conn.commit()
            return None
        if row["expires_at"] < db.now_iso():
            conn.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash,))
            conn.commit()
            return None
        return {"id": row["id"], "username": row["username"], "role": row["role"], "created_at": row["created_at"]}


def current_user(request: Request):
    header = (request.headers.get("Authorization") or "").strip()
    api_token = ""
    if header.lower().startswith("bearer "):
        api_token = header[7:].strip()
    if not api_token:
        api_token = (request.headers.get("X-API-Key") or "").strip()
    if api_token:
        api_user = db.user_from_api_token(api_token)
        if not api_user:
            raise HTTPException(status_code=401, detail="API Token 无效或已撤销")
        return api_user
    user = user_from_token(request.cookies.get(COOKIE_NAME, ""))
    if not user:
        raise HTTPException(status_code=401, detail="请先登录")
    return user


def require_editor(user=Depends(current_user)):
    if user["role"] not in ("admin", "artist"):
        raise HTTPException(status_code=403, detail="需要管理员或画师权限")
    return user


def require_admin(user=Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return user
