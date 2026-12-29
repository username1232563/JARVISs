"""Small local account system for the JARVISs desktop application.

Accounts are intentionally local-first: credentials and session tokens are
stored in a SQLite file under the OpenJarvis config directory.  Passwords are
never stored in plain text.  This is suitable for a personal desktop app; a
public deployment should put the API behind HTTPS and an external identity
provider.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from openjarvis.core.paths import get_config_dir


class AccountCredentials(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=256)


class AccountSession(BaseModel):
    token: str
    username: str


def _hash_password(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)


def _db(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """CREATE TABLE IF NOT EXISTS accounts (
            username TEXT PRIMARY KEY,
            salt BLOB NOT NULL,
            password_hash BLOB NOT NULL,
            created_at REAL NOT NULL
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS account_sessions (
            token_hash BLOB PRIMARY KEY,
            username TEXT NOT NULL,
            expires_at REAL NOT NULL
        )"""
    )
    conn.commit()
    return conn


def create_account_router(db_path: str | Path | None = None) -> APIRouter:
    path = Path(db_path) if db_path else get_config_dir() / "jarviss_accounts.db"
    router = APIRouter(prefix="/v1/account", tags=["account"])

    @router.post("/register", response_model=AccountSession)
    def register(credentials: AccountCredentials) -> AccountSession:
        username = credentials.username.lower()
        salt = secrets.token_bytes(16)
        password_hash = _hash_password(credentials.password, salt)
        conn = _db(path)
        try:
            conn.execute(
                "INSERT INTO accounts(username, salt, password_hash, created_at) VALUES (?, ?, ?, ?)",
                (username, salt, password_hash, time.time()),
            )
            conn.commit()
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail="Username already exists") from exc
        finally:
            conn.close()
        return _new_session(path, username)

    @router.post("/login", response_model=AccountSession)
    def login(credentials: AccountCredentials) -> AccountSession:
        username = credentials.username.lower()
        conn = _db(path)
        row = conn.execute(
            "SELECT salt, password_hash FROM accounts WHERE username = ?", (username,)
        ).fetchone()
        conn.close()
        if row is None or not hmac.compare_digest(
            _hash_password(credentials.password, row["salt"]), row["password_hash"]
        ):
            raise HTTPException(status_code=401, detail="Invalid username or password")
        return _new_session(path, username)

    @router.get("/me")
    def me(token: str) -> dict[str, str]:
        username = _session_user(path, token)
        return {"username": username}

    @router.post("/logout")
    def logout(token: str) -> dict[str, bool]:
        conn = _db(path)
        conn.execute("DELETE FROM account_sessions WHERE token_hash = ?", (_token_hash(token),))
        conn.commit()
        conn.close()
        return {"ok": True}

    return router


def _token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()


def _new_session(path: Path, username: str) -> AccountSession:
    token = secrets.token_urlsafe(32)
    conn = _db(path)
    conn.execute(
        "INSERT INTO account_sessions(token_hash, username, expires_at) VALUES (?, ?, ?)",
        (_token_hash(token), username, time.time() + 30 * 24 * 3600),
    )
    conn.commit()
    conn.close()
    return AccountSession(token=token, username=username)


def _session_user(path: Path, token: str) -> str:
    conn = _db(path)
    row = conn.execute(
        "SELECT username, expires_at FROM account_sessions WHERE token_hash = ?",
        (_token_hash(token),),
    ).fetchone()
    if row and row["expires_at"] <= time.time():
        conn.execute("DELETE FROM account_sessions WHERE token_hash = ?", (_token_hash(token),))
        conn.commit()
        row = None
    conn.close()
    if row is None:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    return str(row["username"])


__all__ = ["create_account_router"]
