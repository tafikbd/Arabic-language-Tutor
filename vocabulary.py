"""Vocabulary menu and smart revision."""
from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from bot.keyboards.menus import main_menu_keyboard, vocab_actions_keyboard
from database.db import get_db
from progress.tracker import apply_srs_review, ensure_srs_entry
from quiz.engine import generate_quiz
from srs.sm2 import quality_from_correct


async def show_vocabulary_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    # Show a sample of recent / random words
    rows = await db.fetchall(
        """
        SELECT v.* FROM vocabulary v
        ORDER BY COALESCE(v.day_introduced, 999), RANDOM()
        LIMIT 5
        """
    )
    if not rows:
        await update.effective_message.reply_text(
            "এখনো কোনো শব্দ নেই। আগে একটি পাঠ সম্পন্ন করুন।",
            reply_markup=main_menu_keyboard(),
        )
        return

    lines = ["📖 *শব্দভান্ডার নমুনা*\n"]
    for r in rows:
        ar = r["arabic_harakat"] or r["arabic"]
        lines.append(f"*{ar}*")
        lines.append(f"  {r['transliteration_bn'] or ''} — {r['meaning_bn']}")
        if r["gulf_variant"] or r["fusha_variant"]:
            lines.append(f"  Gulf: {r['gulf_variant'] or '—'} | Fusha: {r['fusha_variant'] or '—'}")
        lines.append("")
        await ensure_srs_entry(user["id"], r["id"])

    lines.append("আরও শব্দ শিখতে আজকের পাঠ ও কুইজ ব্যবহার করুন।")
    await update.effective_message.reply_text(
        "\n".join(lines),
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )


async def smart_revision(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Review due / difficult words via mini quiz."""
    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    due = await db.fetchall(
        """
        SELECT v.*, s.status FROM vocabulary v
        JOIN user_vocabulary_srs s ON s.vocabulary_id = v.id
        WHERE s.user_id = ?
          AND (s.next_review_date <= date('now') OR s.status IN ('difficult', 'learning'))
        ORDER BY
          CASE s.status WHEN 'difficult' THEN 0 WHEN 'learning' THEN 1 ELSE 2 END,
          s.next_review_date
        LIMIT 20
        """,
        (user["id"],),
    )
    if not due:
        await update.effective_message.reply_text(
            "🎉 এখন কোনো শব্দ রিভিউয়ের জন্য বাকি নেই!\nনতুন পাঠ বা কুইজ করুন।",
            reply_markup=main_menu_keyboard(),
        )
        return

    # Reuse quiz engine with focused pool — simple approach: start regular quiz
    # (engine already prioritizes weak words)
    from bot.handlers.quiz_handler import start_quiz
    await update.effective_message.reply_text(
        f"🔄 স্মার্ট রিভিশন — {len(due)} টি শব্দ প্রাধান্য পাবে।"
    )
    await start_quiz(update, context)


async def vocab_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    parts = (query.data or "").split(":")
    if len(parts) < 3:
        return
    action, vid = parts[1], int(parts[2])
    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    await ensure_srs_entry(user["id"], vid)
    if action == "fav":
        await db.execute(
            "UPDATE user_vocabulary_srs SET is_favorite = 1 - is_favorite WHERE user_id = ? AND vocabulary_id = ?",
            (user["id"], vid),
        )
        await db.commit()
        await query.message.reply_text("⭐ ফেভারিট আপডেট হয়েছে।")
    elif action == "hard":
        await db.execute(
            "UPDATE user_vocabulary_srs SET is_difficult = 1, status = 'difficult' WHERE user_id = ? AND vocabulary_id = ?",
            (user["id"], vid),
        )
        await db.commit()
        await query.message.reply_text("❗ কঠিন হিসেবে চিহ্নিত — রিভিশনে আসবে।")
