"""
Database manager for Password Manager.
Uses SQLite with parameterized queries to prevent SQL injection.
"""

import sqlite3
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent.parent / "database.db"


class DatabaseManager:
    """Manages all SQLite operations for the password manager."""

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._conn: sqlite3.Connection | None = None
        self._initialize_db()

    # ------------------------------------------------------------------
    # Connection management
    # ------------------------------------------------------------------

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _initialize_db(self):
        """Create tables if they do not exist."""
        with self._connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    master_hash   TEXT    NOT NULL,
                    encryption_salt TEXT  NOT NULL,
                    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS credentials (
                    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
                    website            TEXT NOT NULL,
                    username           TEXT NOT NULL,
                    encrypted_password TEXT NOT NULL,
                    notes              TEXT DEFAULT '',
                    created_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
        logger.info("Database initialized at %s", self.db_path)

    # ------------------------------------------------------------------
    # User / master password
    # ------------------------------------------------------------------

    def has_master_password(self) -> bool:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) FROM users").fetchone()
            return row[0] > 0

    def save_master_password(self, master_hash: str, encryption_salt: str):
        """Store the master password hash and encryption salt (first-time setup)."""
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO users (master_hash, encryption_salt) VALUES (?, ?)",
                (master_hash, encryption_salt),
            )

    def get_master_hash(self) -> Optional[str]:
        with self._connect() as conn:
            row = conn.execute("SELECT master_hash FROM users LIMIT 1").fetchone()
            return row["master_hash"] if row else None

    def get_encryption_salt(self) -> Optional[bytes]:
        with self._connect() as conn:
            row = conn.execute("SELECT encryption_salt FROM users LIMIT 1").fetchone()
            if row:
                return bytes.fromhex(row["encryption_salt"])
            return None

    # ------------------------------------------------------------------
    # Credentials CRUD
    # ------------------------------------------------------------------

    def add_credential(
        self,
        website: str,
        username: str,
        encrypted_password: str,
        notes: str = "",
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """INSERT INTO credentials (website, username, encrypted_password, notes)
                   VALUES (?, ?, ?, ?)""",
                (website, username, encrypted_password, notes),
            )
            return cur.lastrowid

    def get_all_credentials(self) -> list[sqlite3.Row]:
        with self._connect() as conn:
            return conn.execute(
                "SELECT * FROM credentials ORDER BY website COLLATE NOCASE"
            ).fetchall()

    def get_credential_by_id(self, credential_id: int) -> Optional[sqlite3.Row]:
        with self._connect() as conn:
            return conn.execute(
                "SELECT * FROM credentials WHERE id = ?", (credential_id,)
            ).fetchone()

    def search_credentials(self, query: str) -> list[sqlite3.Row]:
        """Search credentials by website or username (case-insensitive)."""
        pattern = f"%{query}%"
        with self._connect() as conn:
            return conn.execute(
                """SELECT * FROM credentials
                   WHERE website  LIKE ? COLLATE NOCASE
                      OR username LIKE ? COLLATE NOCASE
                   ORDER BY website COLLATE NOCASE""",
                (pattern, pattern),
            ).fetchall()

    def update_credential(
        self,
        credential_id: int,
        website: str,
        username: str,
        encrypted_password: str,
        notes: str = "",
    ):
        with self._connect() as conn:
            conn.execute(
                """UPDATE credentials
                   SET website = ?, username = ?, encrypted_password = ?,
                       notes = ?, updated_at = ?
                   WHERE id = ?""",
                (website, username, encrypted_password, notes,
                 datetime.now().isoformat(), credential_id),
            )

    def delete_credential(self, credential_id: int):
        with self._connect() as conn:
            conn.execute("DELETE FROM credentials WHERE id = ?", (credential_id,))

    # ------------------------------------------------------------------
    # Backup helpers
    # ------------------------------------------------------------------

    def export_all_raw(self) -> dict:
        """Return all raw (encrypted) data for backup purposes."""
        rows = self.get_all_credentials()
        return {
            "credentials": [dict(r) for r in rows],
        }

    def import_credentials(self, credentials: list[dict]):
        """Bulk-insert credentials from a backup (passwords already encrypted)."""
        with self._connect() as conn:
            for c in credentials:
                conn.execute(
                    """INSERT OR IGNORE INTO credentials
                       (website, username, encrypted_password, notes, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        c.get("website", ""),
                        c.get("username", ""),
                        c.get("encrypted_password", ""),
                        c.get("notes", ""),
                        c.get("created_at", datetime.now().isoformat()),
                        c.get("updated_at", datetime.now().isoformat()),
                    ),
                )
