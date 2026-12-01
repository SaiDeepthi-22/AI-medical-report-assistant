"""Registration / login with salted PBKDF2 password hashing and simple brute-force throttling."""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
import time

from . import db

ITERATIONS = 600_000
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 300
_failed: dict[str, list[float]] = {}


def hash_password(password: str, iterations: int = ITERATIONS) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iterations, salt_hex, digest_hex = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
        )
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def validate_username(username: str) -> str | None:
    if not USERNAME_RE.match(username or ""):
        return "Username must be 3-30 characters: letters, numbers, dot, dash or underscore."
    return None


def validate_password(password: str, username: str = "") -> str | None:
    if len(password or "") < 8:
        return "Password must be at least 8 characters."
    if username and password.lower() == username.lower():
        return "Password must not be the same as the username."
    if password.isdigit() or password.isalpha():
        return "Use a mix of letters and numbers (or symbols) in the password."
    return None


def register(username: str, password: str, confirm: str) -> tuple[bool, str]:
    username = (username or "").strip()
    error = validate_username(username) or validate_password(password, username)
    if error:
        return False, error
    if password != confirm:
        return False, "Passwords do not match."
    try:
        db.create_user(username, hash_password(password))
    except sqlite3.IntegrityError:
        return False, "That username is already taken."
    return True, "Account created. You can log in now."


def _is_locked(username: str) -> bool:
    now = time.time()
    attempts = [t for t in _failed.get(username.lower(), []) if now - t < LOCKOUT_SECONDS]
    _failed[username.lower()] = attempts
    return len(attempts) >= MAX_FAILED_ATTEMPTS


def login(username: str, password: str) -> tuple[bool, str, dict | None]:
    username = (username or "").strip()
    if not username or not password:
        return False, "Enter your username and password.", None
    if _is_locked(username):
        return False, "Too many failed attempts. Please wait a few minutes and try again.", None
    user = db.get_user_by_username(username)
    if user and verify_password(password, user["password_hash"]):
        _failed.pop(username.lower(), None)
        return True, "Logged in.", {"id": user["id"], "username": user["username"],
                                    "created_at": user["created_at"]}
    _failed.setdefault(username.lower(), []).append(time.time())
    return False, "Invalid username or password.", None


def change_password(user_id: int, current: str, new: str, confirm: str) -> tuple[bool, str]:
    user = db.get_user(user_id)
    if not user or not verify_password(current, user["password_hash"]):
        return False, "Current password is incorrect."
    error = validate_password(new, user["username"])
    if error:
        return False, error
    if new != confirm:
        return False, "New passwords do not match."
    db.update_password(user_id, hash_password(new))
    return True, "Password updated."
