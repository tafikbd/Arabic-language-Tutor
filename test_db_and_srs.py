"""Tests for database, user isolation, SM-2, and basic flows."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest
import pytest_asyncio

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ["DATABASE_PATH"] = _tmp.name
os.environ["TELEGRAM_BOT_TOKEN"] = "0000000000:TEST_TOKEN_FOR_UNIT_TESTS_ONLY"
os.environ["GROQ_API_KEY"] = "test_key_not_real"
os.environ["AI_DAILY_LIMIT_FREE"] = "30"

from database.db import Database
from srs.sm2 import calculate_sm2, quality_from_correct
from curriculum.loader import seed_lesson_to_db, get_lesson_for_day
from progress.tracker import apply_srs_review, get_dashboard


@pytest_asyncio.fixture
async def db():
    database = Database(Path(os.environ["DATABASE_PATH"]))
    await database.initialize()
    yield database
    await database.close()


@pytest.mark.asyncio
async def test_schema_created(db):
    row = await db.fetchone("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
    assert row is not None
    row = await db.fetchone("SELECT MAX(version) AS v FROM schema_migrations")
    assert row["v"] >= 1


@pytest.mark.asyncio
async def test_user_registration_and_isolation(db):
    class TU:
        def __init__(self, tid, name):
            self.id = tid
            self.username = name
            self.first_name = name
            self.last_name = None
            self.language_code = "bn"

    u1 = await db.get_or_create_user(TU(1001, "alice"))
    u2 = await db.get_or_create_user(TU(1002, "bob"))
    assert u1["id"] != u2["id"]
    assert u1["telegram_id"] == 1001

    await db.execute(
        "INSERT OR IGNORE INTO lessons (id, day_number, lesson_order, title_bn, content_json) VALUES (1, 1, 1, 't', '{}')"
    )
    await db.execute(
        "INSERT INTO user_lesson_progress (user_id, lesson_id, status) VALUES (?, 1, 'completed')",
        (u1["id"],),
    )
    await db.commit()
    c1 = await db.fetchone(
        "SELECT COUNT(*) AS c FROM user_lesson_progress WHERE user_id = ?", (u1["id"],)
    )
    c2 = await db.fetchone(
        "SELECT COUNT(*) AS c FROM user_lesson_progress WHERE user_id = ?", (u2["id"],)
    )
    assert c1["c"] >= 1
    assert c2["c"] == 0


def test_sm2_fail_resets():
    r = calculate_sm2(quality=1, ease_factor=2.5, interval_days=10, repetitions=3)
    assert r.repetitions == 0
    assert r.interval_days == 1
    assert r.status in ("difficult", "learning")


def test_sm2_success_increases():
    r = calculate_sm2(quality=5, ease_factor=2.5, interval_days=6, repetitions=2)
    assert r.repetitions == 3
    assert r.interval_days >= 6
    assert r.ease_factor >= 2.5


def test_quality_mapping():
    assert quality_from_correct(False) < 3
    assert quality_from_correct(True) >= 3


@pytest.mark.asyncio
async def test_seed_day1_and_vocab(db):
    lesson = get_lesson_for_day(1)
    assert lesson is not None
    lesson_id = await seed_lesson_to_db(lesson)
    assert lesson_id > 0
    rows = await db.fetchall("SELECT * FROM vocabulary")
    assert len(rows) >= 3


@pytest.mark.asyncio
async def test_ai_quota(db):
    class TU:
        id = 2001
        username = "quota"
        first_name = "Q"
        last_name = None
        language_code = "bn"

    user = await db.get_or_create_user(TU())
    await db.execute(
        "UPDATE users SET ai_usage_today = 30, ai_usage_date = date('now'), is_premium = 0 WHERE id = ?",
        (user["id"],),
    )
    await db.commit()
    allowed, used, limit = await db.check_and_increment_ai_quota(user["id"])
    assert allowed is False
    assert used >= 30


@pytest.mark.asyncio
async def test_srs_apply(db):
    class TU:
        id = 3001
        username = "srs"
        first_name = "S"
        last_name = None
        language_code = "bn"

    user = await db.get_or_create_user(TU())
    await db.execute(
        "INSERT INTO vocabulary (arabic, meaning_bn) VALUES ('مرحبا', 'হ্যালো')"
    )
    await db.commit()
    v = await db.fetchone("SELECT id FROM vocabulary WHERE arabic = 'مرحبا'")
    result = await apply_srs_review(user["id"], v["id"], quality=4)
    assert result["interval_days"] >= 1
    assert result["status"] in ("learning", "review", "mastered")


@pytest.mark.asyncio
async def test_dashboard(db):
    class TU:
        id = 4001
        username = "dash"
        first_name = "D"
        last_name = None
        language_code = "bn"

    user = await db.get_or_create_user(TU())
    data = await get_dashboard(user["id"])
    assert "current_day" in data
    assert "progress_percent" in data
