"""User progress tracking and dashboard data."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, Optional

from database.db import get_db


async def update_streak(user_id: int) -> int:
    db = get_db()
    row = await db.fetchone(
        "SELECT streak_days, last_active_date FROM users WHERE id = ?", (user_id,)
    )
    if not row:
        return 0
    today = date.today().isoformat()
    last = row["last_active_date"]
    streak = row["streak_days"] or 0

    if last == today:
        return streak
    if last:
        try:
            last_d = date.fromisoformat(last)
            delta = (date.today() - last_d).days
            if delta == 1:
                streak += 1
            elif delta > 1:
                streak = 1
        except ValueError:
            streak = 1
    else:
        streak = 1

    await db.execute(
        """
        UPDATE users SET streak_days = ?, last_active_date = ?, updated_at = datetime('now')
        WHERE id = ?
        """,
        (streak, today, user_id),
    )
    await db.commit()
    return streak


async def mark_lesson_complete(user_id: int, lesson_id: int, score: float | None = None) -> None:
    db = get_db()
    await db.execute(
        """
        INSERT INTO user_lesson_progress (user_id, lesson_id, status, score, completed_at)
        VALUES (?, ?, 'completed', ?, datetime('now'))
        ON CONFLICT(user_id, lesson_id) DO UPDATE SET
            status = 'completed',
            score = COALESCE(excluded.score, user_lesson_progress.score),
            completed_at = datetime('now')
        """,
        (user_id, lesson_id, score),
    )
    # Advance current_day if appropriate
    lesson = await db.fetchone("SELECT day_number FROM lessons WHERE id = ?", (lesson_id,))
    if lesson:
        user = await db.fetchone("SELECT current_day FROM users WHERE id = ?", (user_id,))
        if user and lesson["day_number"] >= user["current_day"]:
            new_day = min(45, lesson["day_number"] + 1)
            await db.execute(
                "UPDATE users SET current_day = ?, updated_at = datetime('now') WHERE id = ?",
                (new_day, user_id),
            )
    await db.commit()
    await update_streak(user_id)


async def ensure_srs_entry(user_id: int, vocabulary_id: int) -> None:
    db = get_db()
    await db.execute(
        """
        INSERT OR IGNORE INTO user_vocabulary_srs (user_id, vocabulary_id, next_review_date)
        VALUES (?, ?, date('now'))
        """,
        (user_id, vocabulary_id),
    )
    await db.commit()


async def apply_srs_review(
    user_id: int,
    vocabulary_id: int,
    quality: int,
) -> Dict[str, Any]:
    from srs.sm2 import calculate_sm2

    db = get_db()
    await ensure_srs_entry(user_id, vocabulary_id)
    row = await db.fetchone(
        """
        SELECT ease_factor, interval_days, repetitions, correct_count, incorrect_count, review_count
        FROM user_vocabulary_srs
        WHERE user_id = ? AND vocabulary_id = ?
        """,
        (user_id, vocabulary_id),
    )
    result = calculate_sm2(
        quality=quality,
        ease_factor=row["ease_factor"],
        interval_days=row["interval_days"],
        repetitions=row["repetitions"],
    )
    correct_inc = 1 if quality >= 3 else 0
    incorrect_inc = 0 if quality >= 3 else 1
    await db.execute(
        """
        UPDATE user_vocabulary_srs SET
            ease_factor = ?, interval_days = ?, repetitions = ?,
            review_count = review_count + 1,
            correct_count = correct_count + ?,
            incorrect_count = incorrect_count + ?,
            status = ?,
            next_review_date = ?,
            last_review_date = date('now'),
            is_difficult = CASE WHEN ? < 3 THEN 1 ELSE is_difficult END,
            updated_at = datetime('now')
        WHERE user_id = ? AND vocabulary_id = ?
        """,
        (
            result.ease_factor,
            result.interval_days,
            result.repetitions,
            correct_inc,
            incorrect_inc,
            result.status,
            result.next_review_date,
            quality,
            user_id,
            vocabulary_id,
        ),
    )
    await db.commit()
    return {
        "ease_factor": result.ease_factor,
        "interval_days": result.interval_days,
        "status": result.status,
        "next_review_date": result.next_review_date,
    }


async def get_dashboard(user_id: int) -> Dict[str, Any]:
    db = get_db()
    user = await db.fetchone("SELECT * FROM users WHERE id = ?", (user_id,))
    if not user:
        return {}

    completed_lessons = await db.fetchone(
        "SELECT COUNT(*) AS c FROM user_lesson_progress WHERE user_id = ? AND status = 'completed'",
        (user_id,),
    )
    vocab_learned = await db.fetchone(
        "SELECT COUNT(*) AS c FROM user_vocabulary_srs WHERE user_id = ?",
        (user_id,),
    )
    vocab_mastered = await db.fetchone(
        "SELECT COUNT(*) AS c FROM user_vocabulary_srs WHERE user_id = ? AND status = 'mastered'",
        (user_id,),
    )
    due_review = await db.fetchone(
        """
        SELECT COUNT(*) AS c FROM user_vocabulary_srs
        WHERE user_id = ? AND next_review_date <= date('now') AND status != 'mastered'
        """,
        (user_id,),
    )
    quiz_stats = await db.fetchone(
        """
        SELECT COUNT(*) AS attempts, AVG(score) AS avg_score
        FROM quiz_attempts WHERE user_id = ? AND completed_at IS NOT NULL
        """,
        (user_id,),
    )
    speaking_count = await db.fetchone(
        "SELECT COUNT(*) AS c FROM speaking_practice WHERE user_id = ?",
        (user_id,),
    )
    mistakes = await db.fetchone(
        "SELECT COUNT(*) AS c FROM user_mistakes WHERE user_id = ?",
        (user_id,),
    )

    # Weak categories
    weak = await db.fetchall(
        """
        SELECT v.category, COUNT(*) AS cnt
        FROM user_mistakes m
        JOIN vocabulary v ON v.id = m.vocabulary_id
        WHERE m.user_id = ? AND v.category IS NOT NULL
        GROUP BY v.category
        ORDER BY cnt DESC
        LIMIT 5
        """,
        (user_id,),
    )

    total_lessons = 45  # one primary per day
    progress_pct = round((completed_lessons["c"] or 0) / total_lessons * 100, 1)

    return {
        "current_day": user["current_day"],
        "streak_days": user["streak_days"],
        "completed_lessons": completed_lessons["c"] or 0,
        "vocab_learned": vocab_learned["c"] or 0,
        "vocab_mastered": vocab_mastered["c"] or 0,
        "due_for_review": due_review["c"] or 0,
        "quiz_attempts": quiz_stats["attempts"] or 0,
        "quiz_avg_score": round(quiz_stats["avg_score"] or 0, 1),
        "speaking_sessions": speaking_count["c"] or 0,
        "total_mistakes": mistakes["c"] or 0,
        "progress_percent": progress_pct,
        "weak_areas": [r["category"] for r in weak],
        "is_premium": bool(user["is_premium"]),
        "ai_usage_today": user["ai_usage_today"] or 0,
    }


def format_dashboard_bn(data: Dict[str, Any]) -> str:
    if not data:
        return "অগ্রগতি পাওয়া যায়নি।"
    weak = ", ".join(data.get("weak_areas") or []) or "নেই"
    return (
        f"📊 *আমার অগ্রগতি*\n\n"
        f"📅 বর্তমান দিন: *{data['current_day']}* / ৪৫\n"
        f"🔥 স্ট্রিক: *{data['streak_days']}* দিন\n"
        f"✅ সম্পন্ন পাঠ: *{data['completed_lessons']}*\n"
        f"📖 শেখা শব্দ: *{data['vocab_learned']}* (আয়ত্ত: {data['vocab_mastered']})\n"
        f"🔄 রিভিউ বাকি: *{data['due_for_review']}*\n"
        f"🧠 কুইজ: {data['quiz_attempts']} বার (গড় স্কোর: {data['quiz_avg_score']}%)\n"
        f"🗣️ স্পিকিং সেশন: {data['speaking_sessions']}\n"
        f"⚠️ মোট ভুল রেকর্ড: {data['total_mistakes']}\n"
        f"📈 সামগ্রিক অগ্রগতি: *{data['progress_percent']}%*\n"
        f"🎯 দুর্বল ক্ষেত্র: {weak}\n"
    )
