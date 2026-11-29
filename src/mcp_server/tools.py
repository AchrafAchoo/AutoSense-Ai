import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Any


class ApprovalError(ValueError):
    pass


class IdempotencyConflict(ValueError):
    pass


PARTNER_GARAGES = (
    {"garage_id": "partner-lyon-01", "name": "Garage Rhône Auto", "city": "Lyon"},
    {"garage_id": "partner-paris-01", "name": "Atelier République", "city": "Paris"},
)


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


class ApprovalService:
    """Issues content-bound approvals for trusted, out-of-band human reviewers."""

    def __init__(self, secret: bytes | str, *, ttl_seconds: int = 300) -> None:
        self._secret = secret.encode() if isinstance(secret, str) else secret
        if len(self._secret) < 32:
            raise ValueError("Approval HMAC secret must contain at least 32 bytes.")
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive.")
        self._ttl_seconds = ttl_seconds

    @classmethod
    def from_env(cls) -> "ApprovalService":
        secret = os.environ.get("APPROVAL_HMAC_SECRET")
        if not secret:
            raise RuntimeError("Set APPROVAL_HMAC_SECRET before enabling approvals.")
        return cls(secret)

    def approve(
        self,
        *,
        action: str,
        content: dict[str, Any],
        user_id: str,
        idempotency_key: str,
        reviewer_id: str,
    ) -> str:
        """Mint only after a trusted caller has obtained explicit human approval."""
        if not reviewer_id.strip() or not idempotency_key.strip():
            raise ValueError("A reviewer_id and idempotency_key are required.")
        claims = {
            "action": action,
            "content_hash": hashlib.sha256(_canonical_json(content).encode()).hexdigest(),
            "user_id": user_id,
            "idempotency_key": idempotency_key,
            "reviewer_id": reviewer_id,
            "expires_at": int(time.time()) + self._ttl_seconds,
            "nonce": secrets.token_urlsafe(16),
        }
        payload = base64.urlsafe_b64encode(_canonical_json(claims).encode()).decode().rstrip("=")
        signature = hmac.new(self._secret, payload.encode(), hashlib.sha256).hexdigest()
        return f"{payload}.{signature}"

    def verify(
        self,
        token: str,
        *,
        action: str,
        content: dict[str, Any],
        user_id: str,
        idempotency_key: str,
    ) -> None:
        try:
            payload, supplied_signature = token.split(".", 1)
            expected_signature = hmac.new(
                self._secret, payload.encode(), hashlib.sha256
            ).hexdigest()
            if not hmac.compare_digest(expected_signature, supplied_signature):
                raise ApprovalError("Invalid approval token.")
            claims = json.loads(
                base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
            )
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            if isinstance(exc, ApprovalError):
                raise
            raise ApprovalError("Invalid approval token.") from exc
        expected_hash = hashlib.sha256(_canonical_json(content).encode()).hexdigest()
        if (
            not isinstance(claims, dict)
            or claims.get("action") != action
            or claims.get("user_id") != user_id
            or claims.get("idempotency_key") != idempotency_key
            or claims.get("content_hash") != expected_hash
        ):
            raise ApprovalError("Approval does not match this user and exact content.")
        if not isinstance(claims.get("expires_at"), int) or claims["expires_at"] <= int(
            time.time()
        ):
            raise ApprovalError("Approval token has expired.")


class SimulatedMCPServer:
    """Deterministic local MCP-style tools backed by a small SQLite database."""

    def __init__(
        self,
        db_path: str | Path,
        approvals: ApprovalService | None = None,
    ) -> None:
        self.db_path = str(db_path)
        self.approvals = approvals or ApprovalService.from_env()
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS work_orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    idempotency_key TEXT NOT NULL,
                    request_hash TEXT NOT NULL,
                    garage_id TEXT NOT NULL,
                    vehicle_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'open',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(user_id, idempotency_key)
                )"""
            )
            columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(work_orders)")
            }
            if "title" not in columns:
                connection.execute(
                    "ALTER TABLE work_orders ADD COLUMN title TEXT NOT NULL DEFAULT ''"
                )
                connection.execute("UPDATE work_orders SET title = description WHERE title = ''")
            if "status" not in columns:
                connection.execute(
                    "ALTER TABLE work_orders ADD COLUMN status TEXT NOT NULL DEFAULT 'open'"
                )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS vehicle_history (
                    history_id TEXT PRIMARY KEY,
                    vehicle_id TEXT NOT NULL,
                    performed_at TEXT NOT NULL,
                    garage_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS fleet_open_work_orders (
                    work_order_id TEXT PRIMARY KEY,
                    vehicle_id TEXT NOT NULL,
                    garage_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    opened_at TEXT NOT NULL
                )"""
            )
            connection.executemany(
                """INSERT OR IGNORE INTO vehicle_history
                   (history_id, vehicle_id, performed_at, garage_id, title, description)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                [
                    (
                        "history-demo-001",
                        "fleet-42",
                        "2025-02-14",
                        "partner-lyon-01",
                        "Contrôle périodique",
                        "Contrôle des freins et remplacement des plaquettes avant.",
                    ),
                    (
                        "history-demo-002",
                        "fleet-42",
                        "2024-08-03",
                        "partner-lyon-01",
                        "Diagnostic moteur",
                        "Lecture du diagnostic électronique, aucun défaut persistant.",
                    ),
                    (
                        "history-demo-003",
                        "fleet-demo-02",
                        "2025-01-21",
                        "partner-paris-01",
                        "Révision",
                        "Vidange et inspection générale du véhicule.",
                    ),
                ],
            )
            connection.executemany(
                """INSERT OR IGNORE INTO fleet_open_work_orders
                   (work_order_id, vehicle_id, garage_id, title, description, opened_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                [
                    (
                        "open-demo-001",
                        "fleet-42",
                        "partner-lyon-01",
                        "Vérification du voyant moteur",
                        "Contrôler le code défaut avant la prochaine affectation.",
                        "2025-03-01",
                    ),
                    (
                        "open-demo-002",
                        "fleet-demo-02",
                        "partner-paris-01",
                        "Contrôle pneumatique",
                        "Vérifier la pression et l'usure des pneus.",
                        "2025-02-26",
                    ),
                ],
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def list_partner_garages(self, city: str | None = None) -> list[dict[str, str]]:
        garages = [dict(garage) for garage in PARTNER_GARAGES]
        if city is not None:
            garages = [
                garage
                for garage in garages
                if garage["city"].casefold() == city.casefold()
            ]
        return garages

    def get_partner_garages(self, city: str | None = None) -> list[dict[str, str]]:
        return self.list_partner_garages(city)

    def get_vehicle_history(self, vehicle_id: str) -> list[dict[str, str]]:
        if not vehicle_id.strip():
            raise ValueError("vehicle_id is required.")
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT history_id, vehicle_id, performed_at, garage_id, title, description
                   FROM vehicle_history WHERE vehicle_id = ? ORDER BY performed_at DESC""",
                (vehicle_id.strip(),),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_open_work_orders(
        self, vehicle_id: str, *, user_id: str
    ) -> list[dict[str, str]]:
        if not vehicle_id.strip():
            raise ValueError("vehicle_id is required.")
        with self._connect() as connection:
            synthetic = connection.execute(
                """SELECT work_order_id, vehicle_id, garage_id, title, description, opened_at
                   FROM fleet_open_work_orders WHERE vehicle_id = ?""",
                (vehicle_id.strip(),),
            ).fetchall()
            created = connection.execute(
                """SELECT id, vehicle_id, garage_id, title, description, created_at
                   FROM work_orders
                   WHERE user_id = ? AND vehicle_id = ? AND status = 'open'""",
                (user_id, vehicle_id.strip()),
            ).fetchall()
        results = [
            {
                "work_order_id": row["work_order_id"],
                "vehicle_id": row["vehicle_id"],
                "garage_id": row["garage_id"],
                "title": row["title"],
                "description": row["description"],
                "opened_at": row["opened_at"],
            }
            for row in synthetic
        ]
        results.extend(
            {
                "work_order_id": str(row["id"]),
                "vehicle_id": row["vehicle_id"],
                "garage_id": row["garage_id"],
                "title": row["title"],
                "description": row["description"],
                "opened_at": row["created_at"],
            }
            for row in created
        )
        return results

    def create_work_order(
        self,
        *,
        user_id: str,
        garage_id: str,
        vehicle_id: str,
        title: str | None = None,
        description: str,
        approval_token: str | None,
        idempotency_key: str | None,
    ) -> dict[str, Any]:
        if not isinstance(garage_id, str) or garage_id not in {
            garage["garage_id"] for garage in PARTNER_GARAGES
        }:
            raise ValueError("Work orders may only be assigned to partner garages.")
        if (
            not isinstance(vehicle_id, str)
            or (title is not None and not isinstance(title, str))
            or not isinstance(description, str)
            or not vehicle_id.strip()
            or not description.strip()
        ):
            raise ValueError("vehicle_id and description are required.")
        if (
            not isinstance(idempotency_key, str)
            or not idempotency_key.strip()
            or len(idempotency_key) > 128
        ):
            raise ValueError("A valid idempotency_key is required.")
        idempotency_key = idempotency_key.strip()

        content = {
            "garage_id": garage_id,
            "vehicle_id": vehicle_id.strip(),
            "title": (title or description).strip(),
            "description": description.strip(),
        }
        if not content["title"]:
            raise ValueError("title is required.")
        request_hash = hashlib.sha256(_canonical_json(content).encode()).hexdigest()

        # A previously completed identical request is safe to replay. Conflicting
        # reuse of a key is rejected before approval validation or insertion.
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT * FROM work_orders WHERE user_id = ? AND idempotency_key = ?",
                (user_id, idempotency_key),
            ).fetchone()
            if existing is not None:
                if existing["request_hash"] != request_hash:
                    raise IdempotencyConflict(
                        "Idempotency key was used for different content."
                    )
                return self._work_order_result(existing)

            if not approval_token:
                raise ApprovalError("Human approval is required to create a work order.")
            self.approvals.verify(
                approval_token,
                action="create_work_order",
                content=content,
                user_id=user_id,
                idempotency_key=idempotency_key,
            )
            cursor = connection.execute(
                """INSERT INTO work_orders
                   (user_id, idempotency_key, request_hash, garage_id, vehicle_id, title, description)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    user_id,
                    idempotency_key,
                    request_hash,
                    content["garage_id"],
                    content["vehicle_id"],
                    content["title"],
                    content["description"],
                ),
            )
            row = connection.execute(
                "SELECT * FROM work_orders WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return self._work_order_result(row)

    @staticmethod
    def _work_order_result(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "status": "created",
            "work_order_id": row["id"],
            "garage_id": row["garage_id"],
            "vehicle_id": row["vehicle_id"],
            "title": row["title"],
            "description": row["description"],
        }
