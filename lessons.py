"""Lesson, reading and writing handlers."""
from __future__ import annotations

import json
import logging

from telegram import Update
from telegram.ext import ContextTypes

from bot.keyboards.menus import lesson_nav_keyboard, main_menu_keyboard
from curriculum.loader import get_lesson_for_day, seed_lesson_to_db
from database.db import get_db
from progress.tracker import mark_lesson_complete, ensure_srs_entry

logger = logging.getLogger(__name__)


def _format_lesson(lesson: dict, show_english: bool = True) -> str:
    lines = [
        f"📅 *দিন {lesson['day_number']}*",
        f"*{lesson.get('title_bn', '')}*",
        "",
    ]
    objs = lesson.get("objectives_bn") or []
    if objs:
        lines.append("*শেখার লক্ষ্য:*")
        for o in objs:
            lines.append(f"• {o}")
        lines.append("")

    content = lesson.get("content") or {}
    if content.get("intro_bn"):
        lines.append(content["intro_bn"])
        lines.append("")

    for sec in content.get("sections", []):
        title = sec.get("title_bn", "")
        if title:
            lines.append(f"*{title}*")
        stype = sec.get("type")
        if stype == "alphabet":
            for item in sec.get("items", [])[:12]:  # keep message size reasonable
                lines.append(f"`{item['ar']}` — {item['name_bn']} ({item['sound']})")
            if len(sec.get("items", [])) > 12:
                lines.append("_...বাকি অক্ষর পাঠে আছে_")
        elif stype == "harakat":
            for item in sec.get("items", []):
                lines.append(f"{item['symbol']} {item['name_bn']}: {item['sound']} — {item['example']}")
        elif stype == "vocabulary":
            for w in sec.get("words", []):
                ar = w.get("arabic_harakat") or w["arabic"]
                lines.append(f"🔹 *{ar}*")
                lines.append(f"   উচ্চারণ: {w.get('transliteration_bn', '')}")
                lines.append(f"   অর্থ: {w['meaning_bn']}")
                if show_english and w.get("meaning_en"):
                    lines.append(f"   EN: {w['meaning_en']}")
                if w.get("gulf_variant") or w.get("fusha_variant"):
                    lines.append(
                        f"   Gulf: {w.get('gulf_variant', '—')} | Fusha: {w.get('fusha_variant', '—')}"
                    )
                if w.get("example_ar"):
                    lines.append(f"   উদাহরণ: {w['example_ar']}")
                lines.append("")
        elif stype == "notes":
            lines.append(sec.get("text_bn", ""))
        elif stype == "practice":
            for ex in sec.get("exercises", []):
                lines.append(f"✏️ {ex.get('prompt_bn', '')}")
        lines.append("")

    speaking = content.get("speaking_prompts") or []
    if speaking:
        lines.append("*কথা বলার অনুশীলন:*")
        for sp in speaking:
            lines.append(f"• {sp.get('ar')} — {sp.get('bn')}")

    return "\n".join(lines)[:4000]


async def show_daily_lesson(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    day = user["current_day"] or 1
    await show_lesson_day(update, context, day, user_id=user["id"])


async def show_lesson_day(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    day: int,
    user_id: int | None = None,
) -> None:
    lesson = get_lesson_for_day(day)
    msg = update.effective_message
    if not lesson:
        # Placeholder for days not yet fully authored
        text = (
            f"📅 *দিন {day}*\n\n"
            "এই দিনের বিস্তারিত পাঠ শীঘ্রই যোগ করা হবে।\n"
            "ইতিমধ্যে শব্দভান্ডার, কুইজ ও AI টিউটর ব্যবহার করুন।\n\n"
            f"_পাঠ্যক্রম পর্ব অনুযায়ী দিন ১–৪৫ গঠন করা আছে।_"
        )
        target = msg if not update.callback_query else update.callback_query.message
        if update.callback_query:
            await update.callback_query.answer()
            await target.reply_text(text, parse_mode="Markdown", reply_markup=lesson_nav_keyboard(day))
        else:
            await msg.reply_text(text, parse_mode="Markdown", reply_markup=lesson_nav_keyboard(day))
        return

    # Ensure seeded
    lesson_id = await seed_lesson_to_db(lesson)
    text = _format_lesson(lesson)

    # Enroll vocab in SRS for this user
    if user_id:
        db = get_db()
        rows = await db.fetchall(
            "SELECT vocabulary_id FROM lesson_vocabulary WHERE lesson_id = ?",
            (lesson_id,),
        )
        for r in rows:
            await ensure_srs_entry(user_id, r["vocabulary_id"])

    kb = lesson_nav_keyboard(day)
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.message.reply_text(text, parse_mode="Markdown", reply_markup=kb)
    else:
        await msg.reply_text(text, parse_mode="Markdown", reply_markup=kb)


async def lesson_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    data = query.data or ""
    parts = data.split(":")
    db = get_db()
    user = await db.get_or_create_user(update.effective_user)

    if parts[1] == "day" and len(parts) >= 3:
        day = int(parts[2])
        await show_lesson_day(update, context, day, user_id=user["id"])
    elif parts[1] == "complete" and len(parts) >= 3:
        day = int(parts[2])
        lesson = get_lesson_for_day(day)
        if lesson:
            lesson_id = await seed_lesson_to_db(lesson)
            await mark_lesson_complete(user["id"], lesson_id)
            await query.message.reply_text(
                f"✅ দিন {day} এর পাঠ সম্পন্ন হিসেবে চিহ্নিত!\nপরবর্তী পাঠে যেতে পারেন।",
                reply_markup=lesson_nav_keyboard(day),
            )
        else:
            # Still advance day
            await db.execute(
                "UPDATE users SET current_day = MIN(45, current_day + 1), updated_at = datetime('now') WHERE id = ?",
                (user["id"],),
            )
            await db.commit()
            await query.message.reply_text(f"✅ দিন {day} এগিয়ে নেওয়া হয়েছে।")
    elif parts[1] == "speak":
        await query.message.reply_text(
            "🗣️ পাঠ-সংক্রান্ত স্পিকিং: মেনু থেকে «কথা বলার অনুশীলন» বেছে নিন "
            "অথবা AI টিউটরে অনুশীলন করুন।"
        )


async def reading_practice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    day = user["current_day"] or 1
    lesson = get_lesson_for_day(day)
    if not lesson:
        await update.effective_message.reply_text(
            "পড়া অনুশীলনের জন্য আজকের পাঠে আরবি বাক্য দেখুন। "
            "অথবা AI টিউটরে একটি বাক্য চেক করতে বলুন।"
        )
        return
    content = lesson.get("content") or {}
    lines = ["📄 *পড়া অনুশীলন*\n"]
    for sec in content.get("sections", []):
        if sec.get("type") == "vocabulary":
            for w in sec.get("words", []):
                if w.get("example_ar"):
                    lines.append(f"• {w['example_ar']}")
                    lines.append(f"  _{w.get('example_bn', '')}_\n")
    text = "\n".join(lines) if len(lines) > 1 else "আজকের পাঠে পড়ার উদাহরণ নেই।"
    await update.effective_message.reply_text(text, parse_mode="Markdown")


async def writing_practice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data["state"] = "writing"
    await update.effective_message.reply_text(
        "✍️ *লেখা অনুশীলন*\n\n"
        "একটি আরবি বাক্য লিখুন। কোচ মায়া সেটি পরীক্ষা করে "
        "বাংলায় ব্যাখ্যা ও সংশোধন দেবে।\n\n"
        "বাতিল করতে /cancel লিখুন।",
        parse_mode="Markdown",
    )
