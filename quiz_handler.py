"""Quiz handlers."""
from __future__ import annotations

import json
import logging

from telegram import Update
from telegram.ext import ContextTypes

from bot.keyboards.menus import main_menu_keyboard, quiz_options_keyboard
from bot.states import conversation as st
from database.db import get_db
from progress.tracker import apply_srs_review
from quiz.engine import generate_quiz, check_answer, Question
from srs.sm2 import quality_from_correct

logger = logging.getLogger(__name__)


async def start_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    questions = await generate_quiz(user["id"], num_questions=8)
    if not questions:
        await update.effective_message.reply_text(
            "পর্যাপ্ত শব্দ নেই। আগে কয়েকটি পাঠ সম্পন্ন করুন বা শব্দভান্ডার দেখুন।",
            reply_markup=main_menu_keyboard(),
        )
        return

    context.user_data[st.QUIZ_QUESTIONS] = [q.to_dict() for q in questions]
    context.user_data[st.QUIZ_INDEX] = 0
    context.user_data[st.QUIZ_SCORE] = 0
    context.user_data[st.QUIZ_ANSWERS] = []
    context.user_data[st.STATE] = st.S_QUIZ
    await _send_question(update, context)


async def daily_test(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text("📝 দৈনিক টেস্ট শুরু হচ্ছে (শব্দ কুইজ)...")
    await start_quiz(update, context)


async def weekly_test(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    questions = await generate_quiz(user["id"], num_questions=15)
    if not questions:
        await update.effective_message.reply_text("পর্যাপ্ত শব্দ নেই।", reply_markup=main_menu_keyboard())
        return
    context.user_data[st.QUIZ_QUESTIONS] = [q.to_dict() for q in questions]
    context.user_data[st.QUIZ_INDEX] = 0
    context.user_data[st.QUIZ_SCORE] = 0
    context.user_data[st.QUIZ_ANSWERS] = []
    context.user_data[st.STATE] = st.S_QUIZ
    await update.effective_message.reply_text("📅 সাপ্তাহিক টেস্ট (১৫টি প্রশ্ন)")
    await _send_question(update, context)


def _dict_to_question(d: dict) -> Question:
    return Question(
        qtype=d["qtype"],
        prompt_bn=d["prompt_bn"],
        prompt_ar=d.get("prompt_ar") or "",
        options=d.get("options") or [],
        correct=d.get("correct") or "",
        correct_index=d.get("correct_index", -1),
        explanation_bn=d.get("explanation_bn") or "",
        vocab_id=d.get("vocab_id"),
        metadata=d.get("metadata") or {},
    )


async def _send_question(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    idx = context.user_data.get(st.QUIZ_INDEX, 0)
    questions = context.user_data.get(st.QUIZ_QUESTIONS, [])
    if idx >= len(questions):
        await _finish_quiz(update, context)
        return

    q = _dict_to_question(questions[idx])
    total = len(questions)
    text = f"🧠 *প্রশ্ন {idx + 1}/{total}*\n\n{q.prompt_bn}"
    if q.prompt_ar:
        text += f"\n\n`{q.prompt_ar}`"

    msg = update.effective_message
    if q.options:
        await msg.reply_text(
            text,
            parse_mode="Markdown",
            reply_markup=quiz_options_keyboard(q.options, idx),
        )
    else:
        text += "\n\n_উত্তর টেক্সট হিসেবে লিখুন:_"
        await msg.reply_text(text, parse_mode="Markdown")


async def quiz_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    data = query.data or ""
    parts = data.split(":")
    if len(parts) < 3:
        return

    action = parts[1]
    idx = int(parts[2])
    questions = context.user_data.get(st.QUIZ_QUESTIONS, [])
    if idx >= len(questions):
        return
    q = _dict_to_question(questions[idx])

    if action == "skip":
        context.user_data[st.QUIZ_ANSWERS].append({"correct": False, "skipped": True})
        context.user_data[st.QUIZ_INDEX] = idx + 1
        await query.message.reply_text("⏭ স্কিপ করা হয়েছে।")
        await _send_question(update, context)
        return

    if action == "ans" and len(parts) >= 4:
        opt_i = int(parts[3])
        user_answer = q.options[opt_i] if 0 <= opt_i < len(q.options) else ""
        is_ok, feedback = check_answer(q, user_answer)
        score = context.user_data.get(st.QUIZ_SCORE, 0)
        if is_ok:
            context.user_data[st.QUIZ_SCORE] = score + 1
        context.user_data[st.QUIZ_ANSWERS].append({"correct": is_ok, "answer": user_answer})

        # SRS update
        db = get_db()
        user = await db.get_or_create_user(update.effective_user)
        if q.vocab_id:
            quality = quality_from_correct(is_ok)
            await apply_srs_review(user["id"], q.vocab_id, quality)
            if not is_ok:
                await db.execute(
                    """
                    INSERT INTO user_mistakes (user_id, vocabulary_id, mistake_type, user_answer, correct_answer, explanation_bn)
                    VALUES (?, ?, 'vocab', ?, ?, ?)
                    """,
                    (user["id"], q.vocab_id, user_answer, q.correct, q.explanation_bn),
                )
                await db.commit()

        await query.message.reply_text(feedback)
        context.user_data[st.QUIZ_INDEX] = idx + 1
        await _send_question(update, context)


async def handle_quiz_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Handle free-text answers during quiz. Returns True if handled."""
    if context.user_data.get(st.STATE) != st.S_QUIZ:
        return False
    idx = context.user_data.get(st.QUIZ_INDEX, 0)
    questions = context.user_data.get(st.QUIZ_QUESTIONS, [])
    if idx >= len(questions):
        return False
    q = _dict_to_question(questions[idx])
    if q.options:
        return False  # expect button

    user_answer = update.effective_message.text or ""
    is_ok, feedback = check_answer(q, user_answer)
    if is_ok:
        context.user_data[st.QUIZ_SCORE] = context.user_data.get(st.QUIZ_SCORE, 0) + 1
    context.user_data[st.QUIZ_ANSWERS].append({"correct": is_ok, "answer": user_answer})

    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    if q.vocab_id:
        await apply_srs_review(user["id"], q.vocab_id, quality_from_correct(is_ok))

    await update.effective_message.reply_text(feedback)
    context.user_data[st.QUIZ_INDEX] = idx + 1
    await _send_question(update, context)
    return True


async def _finish_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    score = context.user_data.get(st.QUIZ_SCORE, 0)
    total = len(context.user_data.get(st.QUIZ_QUESTIONS, []))
    pct = round(100 * score / total, 1) if total else 0
    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    await db.execute(
        """
        INSERT INTO quiz_attempts (user_id, quiz_type, score, total_questions, correct_answers, details_json, completed_at)
        VALUES (?, 'vocabulary', ?, ?, ?, ?, datetime('now'))
        """,
        (
            user["id"],
            pct,
            total,
            score,
            json.dumps(context.user_data.get(st.QUIZ_ANSWERS, []), ensure_ascii=False),
        ),
    )
    await db.commit()

    for key in (st.QUIZ_QUESTIONS, st.QUIZ_INDEX, st.QUIZ_SCORE, st.QUIZ_ANSWERS, st.STATE):
        context.user_data.pop(key, None)

    msg = update.effective_message
    await msg.reply_text(
        f"🏁 *কুইজ শেষ!*\n\nস্কোর: *{score}/{total}* ({pct}%)\n\n"
        "ভুল শব্দগুলো স্মার্ট রিভিশনে আসবে।",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )
