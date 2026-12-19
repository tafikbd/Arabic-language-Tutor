"""Database connection, initialization, and migration helpers."""
from __future__ import annotations

import asyncio
import logging
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import aiosqlite

from config.settings import get_settings

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 1
SCHEMA_PATH = Path(__file__).parent / "schema.sql"


class Database:
    def __init__(self, db_path: Optional[Path] = None):
        settings = get_settings()
        self.db_path = db_path or settings.db_path
        self._conn: Optional[aiosqlite.Connection] = None

    async def connect(self) -> aiosqlite.Connection:
        if self._conn is None:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = await aiosqlite.connect(str(self.db_path))
            self._conn.row_factory = aiosqlite.Row
            await self._conn.execute("PRAGMA foreign_keys = ON")
            await self._conn.execute("PRAGMA journal_mode = WAL")
            await self._conn.execute("PRAGMA busy_timeout = 5000")
        return self._conn

    async def close(self) -> None:
        if self._conn:
            await self._conn.close()
            self._conn = None

    async def execute(self, sql: str, params: tuple | dict = ()) -> aiosqlite.Cursor:
        conn = await self.connect()
        return await conn.execute(sql, params)

    async def executemany(self, sql: str, params_seq) -> aiosqlite.Cursor:
        conn = await self.connect()
        return await conn.executemany(sql, params_seq)

    async def fetchone(self, sql: str, params: tuple | dict = ()) -> Optional[aiosqlite.Row]:
        cursor = await self.execute(sql, params)
        return await cursor.fetchone()

    async def fetchall(self, sql: str, params: tuple | dict = ()) -> list:
        cursor = await self.execute(sql, params)
        return await cursor.fetchall()

    async def commit(self) -> None:
        conn = await self.connect()
        await conn.commit()

    async def executescript(self, script: str) -> None:
        conn = await self.connect()
        await conn.executescript(script)
        await conn.commit()

    async def initialize(self) -> None:
        """Create schema if needed and apply migrations."""
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        await self.executescript(schema_sql)

        row = await self.fetchone("SELECT MAX(version) AS v FROM schema_migrations")
        current = row["v"] if row and row["v"] is not None else 0

        if current < SCHEMA_VERSION:
            await self.execute(
                "INSERT INTO schema_migrations (version, description) VALUES (?, ?)",
                (SCHEMA_VERSION, "Initial schema"),
            )
            await self.commit()
            logger.info("Applied schema version %s", SCHEMA_VERSION)
        else:
            logger.info("Database already at schema version %s", current)

    async def backup(self, dest: Optional[Path] = None) -> Path:
        settings = get_settings()
        backup_dir = Path(settings.backup_dir)
        backup_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        dest = dest or backup_dir / f"qatar_arabic_{ts}.db"
        # Ensure WAL is checkpointed
        await self.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        await self.commit()
        shutil.copy2(self.db_path, dest)
        logger.info("Backup created: %s", dest)
        return dest

    async def get_user_by_telegram_id(self, telegram_id: int) -> Optional[aiosqlite.Row]:
        return await self.fetchone(
            "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
        )

    async def create_user(
        self,
        telegram_id: int,
        username: str | None = None,
        first_name: str | None = None,
        last_name: str | None = None,
        language_code: str = "bn",
    ) -> int:
        cursor = await self.execute(
            """
            INSERT INTO users (telegram_id, username, first_name, last_name, language_code, last_active_date)
            VALUES (?, ?, ?, ?, ?, date('now'))
            """,
            (telegram_id, username, first_name, last_name, language_code),
        )
        await self.commit()
        user_id = cursor.lastrowid
        await self.execute(
            "INSERT INTO user_settings (user_id) VALUES (?)", (user_id,)
        )
        await self.commit()
        return user_id

    async def get_or_create_user(self, telegram_user) -> aiosqlite.Row:
        row = await self.get_user_by_telegram_id(telegram_user.id)
        if row:
            await self.execute(
                """
                UPDATE users SET username = ?, first_name = ?, last_name = ?,
                    last_active_date = date('now'), updated_at = datetime('now')
                WHERE telegram_id = ?
                """,
                (
                    telegram_user.username,
                    telegram_user.first_name,
                    telegram_user.last_name,
                    telegram_user.id,
                ),
            )
            await self.commit()
            return await self.get_user_by_telegram_id(telegram_user.id)
        await self.create_user(
            telegram_id=telegram_user.id,
            username=telegram_user.username,
            first_name=telegram_user.first_name,
            last_name=telegram_user.last_name,
            language_code=getattr(telegram_user, "language_code", None) or "bn",
        )
        return await self.get_user_by_telegram_id(telegram_user.id)

    async def check_and_increment_ai_quota(self, user_id: int) -> tuple[bool, int, int]:
        """
        Atomically check and increment daily AI usage.
        Returns (allowed, used, limit).
        """
        settings = get_settings()
        row = await self.fetchone(
            "SELECT is_premium, ai_usage_today, ai_usage_date FROM users WHERE id = ?",
            (user_id,),
        )
        if not row:
            return False, 0, 0

        limit = (
            settings.ai_daily_limit_premium
            if row["is_premium"]
            else settings.ai_daily_limit_free
        )
        today = datetime.utcnow().strftime("%Y-%m-%d")
        used = row["ai_usage_today"] or 0
        if row["ai_usage_date"] != today:
            used = 0

        if used >= limit:
            return False, used, limit

        await self.execute(
            """
            UPDATE users
            SET ai_usage_today = ?, ai_usage_date = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (used + 1, today, user_id),
        )
        await self.commit()
        return True, used + 1, limit


# Global singleton for convenience
_db: Optional[Database] = None


def get_db() -> Database:
    global _db
    if _db is None:
        _db = Database()
    return _db


async def init_db() -> Database:
    db = get_db()
    await db.initialize()
    return db
