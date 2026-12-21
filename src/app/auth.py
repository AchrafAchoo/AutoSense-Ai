import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any


_PASSWORD_ROUNDS = 310_000


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: str
    username: str
    groups: tuple[str, ...]

    @property
    def groupes_acces(self) -> tuple[str, ...]:
        return self.groups


class AuthStore:
    """Local account store; accounts are provisioned by trusted application code."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = str(db_path)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS app_users (
                    user_id TEXT PRIMARY KEY,
                    username TEXT NOT NULL UNIQUE,
                    password_salt BLOB NOT NULL,
                    password_hash BLOB NOT NULL,
                    groups_json TEXT NOT NULL
                )"""
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def add_user(
        self, username: str, password: str, groups: list[str] | tuple[str, ...]
    ) -> AuthenticatedUser:
        username = username.strip().casefold()
        if not username or len(username) > 128:
            raise ValueError("username must be between 1 and 128 characters.")
        if len(password) < 12:
            raise ValueError("password must be at least 12 characters.")
        if not groups or any(not isinstance(group, str) or not group for group in groups):
            raise ValueError("At least one valid access group is required.")
        salt = secrets.token_bytes(16)
        password_hash = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), salt, _PASSWORD_ROUNDS
        )
        user_id = secrets.token_urlsafe(16)
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO app_users
                   (user_id, username, password_salt, password_hash, groups_json)
                   VALUES (?, ?, ?, ?, ?)""",
                (user_id, username, salt, password_hash, json.dumps(list(dict.fromkeys(groups)))),
            )
        return AuthenticatedUser(
            user_id=user_id,
            username=username,
            groups=tuple(dict.fromkeys(groups)),
        )

    def authenticate(self, username: str, password: str) -> AuthenticatedUser | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM app_users WHERE username = ?", (username.strip().casefold(),)
            ).fetchone()
        if row is None:
            # Keep the work factor similar for unknown usernames.
            hashlib.pbkdf2_hmac("sha256", password.encode(), b"\0" * 16, _PASSWORD_ROUNDS)
            return None
        candidate = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), row["password_salt"], _PASSWORD_ROUNDS
        )
        if not hmac.compare_digest(candidate, row["password_hash"]):
            return None
        return AuthenticatedUser(
            user_id=row["user_id"],
            username=row["username"],
            groups=tuple(json.loads(row["groups_json"])),
        )

    def get_user(self, user_id: str) -> AuthenticatedUser | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM app_users WHERE user_id = ?", (user_id,)
            ).fetchone()
        if row is None:
            return None
        return AuthenticatedUser(
            user_id=row["user_id"],
            username=row["username"],
            groups=tuple(json.loads(row["groups_json"])),
        )


class SessionTokens:
    def __init__(self, secret: bytes | str, *, ttl_seconds: int = 3600) -> None:
        self._secret = secret.encode() if isinstance(secret, str) else secret
        if len(self._secret) < 32:
            raise ValueError("APP_SECRET_KEY must contain at least 32 bytes.")
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive.")
        self._ttl_seconds = ttl_seconds

    @classmethod
    def from_env(cls) -> "SessionTokens":
        secret = os.environ.get("APP_SECRET_KEY")
        if not secret:
            raise RuntimeError("Set APP_SECRET_KEY before starting the application.")
        return cls(secret)

    def issue(self, user_id: str) -> str:
        claims = {
            "user_id": user_id,
            "expires_at": int(time.time()) + self._ttl_seconds,
            "nonce": secrets.token_urlsafe(12),
        }
        payload = base64.urlsafe_b64encode(
            json.dumps(claims, sort_keys=True, separators=(",", ":")).encode()
        ).decode().rstrip("=")
        signature = hmac.new(self._secret, payload.encode(), hashlib.sha256).hexdigest()
        return f"{payload}.{signature}"

    def user_id_from_token(self, token: str) -> str | None:
        try:
            payload, supplied_signature = token.split(".", 1)
            expected_signature = hmac.new(
                self._secret, payload.encode(), hashlib.sha256
            ).hexdigest()
            if not hmac.compare_digest(expected_signature, supplied_signature):
                return None
            claims: dict[str, Any] = json.loads(
                base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
            )
            user_id = claims.get("user_id")
            expires_at = claims.get("expires_at")
            if (
                not isinstance(user_id, str)
                or not isinstance(expires_at, int)
                or expires_at < int(time.time())
            ):
                return None
            return user_id
        except (ValueError, TypeError, json.JSONDecodeError):
            return None
