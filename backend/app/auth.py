"""Accounts and sign-in for the Shomri demo.

- Passwords are hashed with scrypt (standard library).
- A signed JWT goes in an httpOnly cookie, so page scripts can't read it.
  API clients may send the same token as `Authorization: Bearer <token>`.
- `identify(request)` turns a token into the signed-in user; the feedback kit
  uses it to know who is reporting.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal, Optional

import jwt
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

COOKIE = "shomri_session"
TOKEN_DAYS = 7
Role = Literal["staff", "member"]


class Users:
    def __init__(self, data_dir: Path):
        data_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(data_dir / "auth.db", check_same_thread=False)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL, "
            "role TEXT NOT NULL, title TEXT, password TEXT NOT NULL, created_at TEXT NOT NULL)"
        )
        self._db.commit()

    @staticmethod
    def _hash(password: str, salt: bytes | None = None) -> str:
        salt = salt or os.urandom(16)
        digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
        return f"scrypt${salt.hex()}${digest.hex()}"

    @classmethod
    def _check(cls, password: str, stored: str) -> bool:
        try:
            _, salt, _digest = stored.split("$")
        except ValueError:
            return False
        return hmac.compare_digest(cls._hash(password, bytes.fromhex(salt)), stored)

    def _row(self, row) -> dict[str, Any] | None:
        if not row:
            return None
        return {"id": row[0], "email": row[1], "name": row[2], "role": row[3], "title": row[4]}

    def by_id(self, user_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self._row(self._db.execute("SELECT id, email, name, role, title FROM users WHERE id = ?", (user_id,)).fetchone())

    def staff_names(self) -> list[str]:
        with self._lock:
            return [r[0] for r in self._db.execute("SELECT name FROM users WHERE role = 'staff' ORDER BY created_at").fetchall()]

    def create(self, email: str, name: str, password: str, role: Role = "member", title: str | None = None) -> dict[str, Any]:
        user_id = f"u-{uuid.uuid4().hex[:12]}"
        with self._lock:
            try:
                self._db.execute(
                    "INSERT INTO users (id, email, name, role, title, password, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (user_id, email.lower(), name, role, title, self._hash(password), datetime.now(timezone.utc).isoformat()),
                )
                self._db.commit()
            except sqlite3.IntegrityError:
                raise HTTPException(409, "An account with this email already exists. Sign in instead.")
        return {"id": user_id, "email": email.lower(), "name": name, "role": role, "title": title}

    def verify(self, email: str, password: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._db.execute("SELECT id, email, name, role, title, password FROM users WHERE email = ?", (email.lower(),)).fetchone()
        if not row or not self._check(password, row[5]):
            return None
        return self._row(row[:5])

    def has_staff(self) -> bool:
        with self._lock:
            return self._db.execute("SELECT 1 FROM users WHERE role = 'staff' LIMIT 1").fetchone() is not None


class SignUp(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=5, max_length=200)
    password: str = Field(min_length=8, max_length=200)


class SignIn(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


def _secret(data_dir: Path) -> str:
    if os.environ.get("AUTH_SECRET"):
        return os.environ["AUTH_SECRET"]
    path = data_dir / ".auth-secret"
    if not path.exists():
        path.write_text(secrets.token_urlsafe(48), encoding="utf-8")
    return path.read_text(encoding="utf-8").strip()


def create_auth(data_dir: Path, secure_cookies: bool = False):
    users = Users(data_dir)
    secret = _secret(data_dir)
    router = APIRouter(prefix="/api/auth", tags=["auth"])

    def issue(response: Response, user: dict[str, Any]) -> None:
        now = datetime.now(timezone.utc)
        token = jwt.encode(
            {"sub": user["id"], "name": user["name"], "email": user["email"], "role": user["role"], "iat": now, "exp": now + timedelta(days=TOKEN_DAYS)},
            secret,
            algorithm="HS256",
        )
        response.set_cookie(COOKIE, token, max_age=TOKEN_DAYS * 86400, httponly=True, samesite="lax", secure=secure_cookies, path="/")

    def identify(request: Request) -> dict[str, Any] | None:
        """The signed-in user from the session cookie or a Bearer token, or None for a visitor."""
        token = request.cookies.get(COOKIE)
        header = request.headers.get("authorization", "")
        if header.lower().startswith("bearer "):
            token = header[7:].strip()
        if not token:
            return None
        try:
            claims = jwt.decode(token, secret, algorithms=["HS256"])
        except jwt.PyJWTError:
            return None
        user = users.by_id(claims.get("sub", ""))  # re-read so removed users and role changes apply at once
        return user

    @router.post("/signup", status_code=201)
    def signup(body: SignUp, response: Response):
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", body.email):
            raise HTTPException(422, "Enter a valid email address.")
        user = users.create(body.email.strip(), body.name.strip(), body.password)
        issue(response, user)
        return user

    @router.post("/signin")
    def signin(body: SignIn, response: Response):
        user = users.verify(body.email.strip(), body.password)
        if not user:
            raise HTTPException(401, "That email and password don't match an account.")
        issue(response, user)
        return user

    @router.post("/signout")
    def signout(response: Response):
        response.delete_cookie(COOKIE, path="/")
        return {"ok": True}

    @router.get("/me")
    def me(request: Request):
        user = identify(request)
        if not user:
            raise HTTPException(401, "Not signed in.")
        return user

    return router, identify, users
