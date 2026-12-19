"""Curriculum loader — loads day lessons and seeds vocabulary."""
from __future__ import annotations

import importlib
import json
import logging
from typing import Any, Dict, List, Optional

from database.db import get_db

logger = logging.getLogger(__name__)

# Registry of available day modules (extend as content is added)
AVAILABLE_DAYS = list(range(1, 46))  # 1..45


def _load_day_module(day: int) -> Optional[Dict[str, Any]]:
    """Dynamically import curriculum.days.day_XX if present."""
    mod_name = f"curriculum.days.day_{day:02d}"
    try:
        mod = importlib.import_module(mod_name)
        return getattr(mod, "LESSON", None)
    except ModuleNotFoundError:
        return None
    except Exception as e:
        logger.warning("Failed to load day %s: %s", day, e)
        return None


def get_lesson_for_day(day: int) -> Optional[Dict[str, Any]]:
    if day < 1 or day > 45:
        return None
    return _load_day_module(day)


async def seed_lesson_to_db(lesson: Dict[str, Any]) -> int:
    """Insert or update a lesson and its vocabulary into the database."""
    db = get_db()
    content_json = json.dumps(lesson.get("content", {}), ensure_ascii=False)

    existing = await db.fetchone(
        "SELECT id FROM lessons WHERE day_number = ? AND lesson_order = ?",
        (lesson["day_number"], lesson.get("lesson_order", 1)),
    )
    if existing:
        lesson_id = existing["id"]
        await db.execute(
            """
            UPDATE lessons SET title_bn=?, title_ar=?, title_en=?, objectives_bn=?,
                content_json=?, dialect_focus=?, estimated_minutes=?
            WHERE id=?
            """,
            (
                lesson.get("title_bn"),
                lesson.get("title_ar"),
                lesson.get("title_en"),
                json.dumps(lesson.get("objectives_bn", []), ensure_ascii=False),
                content_json,
                lesson.get("dialect_focus", "both"),
                lesson.get("estimated_minutes", 20),
                lesson_id,
            ),
        )
    else:
        cursor = await db.execute(
            """
            INSERT INTO lessons (day_number, lesson_order, title_bn, title_ar, title_en,
                objectives_bn, content_json, dialect_focus, estimated_minutes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                lesson["day_number"],
                lesson.get("lesson_order", 1),
                lesson.get("title_bn"),
                lesson.get("title_ar"),
                lesson.get("title_en"),
                json.dumps(lesson.get("objectives_bn", []), ensure_ascii=False),
                content_json,
                lesson.get("dialect_focus", "both"),
                lesson.get("estimated_minutes", 20),
            ),
        )
        lesson_id = cursor.lastrowid

    # Seed vocabulary from content
    content = lesson.get("content", {})
    for section in content.get("sections", []):
        if section.get("type") != "vocabulary":
            continue
        for w in section.get("words", []):
            await _upsert_vocabulary(w, day_introduced=lesson["day_number"], lesson_id=lesson_id)

    await db.commit()
    return lesson_id


async def _upsert_vocabulary(w: Dict[str, Any], day_introduced: int, lesson_id: int) -> int:
    db = get_db()
    arabic = w["arabic"]
    existing = await db.fetchone(
        "SELECT id FROM vocabulary WHERE arabic = ? AND meaning_bn = ?",
        (arabic, w.get("meaning_bn")),
    )
    if existing:
        vocab_id = existing["id"]
        await db.execute(
            """
            UPDATE vocabulary SET arabic_harakat=?, transliteration_bn=?, meaning_en=?,
                category=?, example_ar=?, example_bn=?, gulf_variant=?, fusha_variant=?,
                day_introduced=COALESCE(day_introduced, ?)
            WHERE id=?
            """,
            (
                w.get("arabic_harakat"),
                w.get("transliteration_bn"),
                w.get("meaning_en"),
                w.get("category"),
                w.get("example_ar"),
                w.get("example_bn"),
                w.get("gulf_variant"),
                w.get("fusha_variant"),
                day_introduced,
                vocab_id,
            ),
        )
    else:
        cursor = await db.execute(
            """
            INSERT INTO vocabulary (arabic, arabic_harakat, transliteration_bn, meaning_bn,
                meaning_en, category, example_ar, example_bn, gulf_variant, fusha_variant,
                day_introduced)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                arabic,
                w.get("arabic_harakat"),
                w.get("transliteration_bn"),
                w.get("meaning_bn"),
                w.get("meaning_en"),
                w.get("category"),
                w.get("example_ar"),
                w.get("example_bn"),
                w.get("gulf_variant"),
                w.get("fusha_variant"),
                day_introduced,
            ),
        )
        vocab_id = cursor.lastrowid

    # Link to lesson
    await db.execute(
        """
        INSERT OR IGNORE INTO lesson_vocabulary (lesson_id, vocabulary_id)
        VALUES (?, ?)
        """,
        (lesson_id, vocab_id),
    )
    return vocab_id


async def seed_all_available_lessons() -> int:
    """Seed all day modules that exist on disk."""
    count = 0
    for day in AVAILABLE_DAYS:
        lesson = get_lesson_for_day(day)
        if lesson:
            await seed_lesson_to_db(lesson)
            count += 1
            logger.info("Seeded day %s: %s", day, lesson.get("title_bn"))
    return count


def list_curriculum_overview() -> List[Dict[str, Any]]:
    """Return high-level curriculum map (even for days without full content yet)."""
    phases = [
        (1, 5, "আরবি ভিত্তি", "Arabic Foundations"),
        (6, 10, "মৌলিক কথোপকথন", "Basic Conversation"),
        (11, 21, "কাতারের দৈনন্দিন জীবন", "Daily Qatar Life"),
        (22, 31, "কর্মক্ষেত্রের আরবি", "Workplace Arabic"),
        (32, 36, "শোনা ও বলা অনুশীলন", "Listening & Speaking Intensive"),
        (37, 40, "পড়া, লেখা ও ব্যাকরণ", "Reading, Writing & Grammar"),
        (41, 45, "চূড়ান্ত ব্যবহারিক প্রশিক্ষণ", "Final Practical Training"),
    ]
    overview = []
    for start, end, title_bn, title_en in phases:
        overview.append(
            {
                "start_day": start,
                "end_day": end,
                "title_bn": title_bn,
                "title_en": title_en,
                "days": list(range(start, end + 1)),
            }
        )
    return overview
