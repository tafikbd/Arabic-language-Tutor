"""Start, help, and main menu handlers."""
from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import ContextTypes

from bot.keyboards.menus import main_menu_keyboard
from database.db import get_db
from progress.tracker import update_streak

logger = logging.getLogger(__name__)

WELCOME_BN = """
🌟 *Qatar Arabic AI Tutor*-এ স্বাগতম!

আমি *কোচ মায়া* — আপনার আরবি শিক্ষক।

🎯 আমরা শিখব:
• কাতারি / গাল্ফ আরবি (ব্যবহারিক)
• আধুনিক আদর্শ আরবি — ফুসহা

📅 ৪৫ দিনের স্ট্রাকচার্ড কোর্স
🗣️ কথা বলা, শোনা, পড়া, লেখা
🧠 স্মার্ট শব্দ রিভিশন ও কুইজ

নিচের মেনু থেকে শুরু করুন। সফলতা আপনার সাথেই! 💪
""".strip()


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    await update_streak(user["id"])
    await update.effective_message.reply_text(
        WELCOME_BN,
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "*সহায়িকা*\n\n"
        "/start — বট চালু ও মেনু\n"
        "/lesson — আজকের পাঠ\n"
        "/quiz — শব্দ কুইজ\n"
        "/progress — অগ্রগতি\n"
        "/tutor — AI টিউটর (কোচ মায়া)\n"
        "/cancel — বর্তমান ধাপ বাতিল\n\n"
        "সব ফিচার নিচের বোতাম দিয়েও ব্যবহার করতে পারবেন।"
    )
    await update.effective_message.reply_text(text, parse_mode="Markdown")


async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    await query.message.reply_text(
        "🏠 মূল মেনু",
        reply_markup=main_menu_keyboard(),
    )


async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.clear()
    await update.effective_message.reply_text(
        "বাতিল করা হয়েছে। মেনুতে ফিরে যান।",
        reply_markup=main_menu_keyboard(),
    )


async def text_router(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Route reply-keyboard button texts to feature handlers."""
    text = (update.effective_message.text or "").strip()
    from bot.handlers import lessons, vocabulary, quiz_handler, tutor, roleplay, progress_handler, speaking, settings_handler

    mapping = {
        "📚 আজকের পাঠ": lessons.show_daily_lesson,
        "📖 শব্দভান্ডার": vocabulary.show_vocabulary_menu,
        "🧠 শব্দ কুইজ": quiz_handler.start_quiz,
        "🔄 স্মার্ট রিভিশন": vocabulary.smart_revision,
        "🗣️ কথা বলার অনুশীলন": speaking.start_speaking,
        "🎧 শোনার অনুশীলন": speaking.start_listening,
        "📄 পড়া": lessons.reading_practice,
        "✍️ লেখা": lessons.writing_practice,
        "🤖 AI টিউটর": tutor.start_tutor,
        "🎭 রোলপ্লে": roleplay.show_scenarios,
        "📊 আমার অগ্রগতি": progress_handler.show_progress,
        "✅ দৈনিক টেস্ট": quiz_handler.daily_test,
        "📅 সাপ্তাহিক টেস্ট": quiz_handler.weekly_test,
        "⚙️ সেটিংস": settings_handler.show_settings,
    }
    handler = mapping.get(text)
    if handler:
        await handler(update, context)
    else:
        # If in AI mode, forward to tutor
        if context.user_data.get("ai_mode"):
            await tutor.handle_tutor_message(update, context)
        elif context.user_data.get("state") == "roleplay":
            await roleplay.handle_roleplay_message(update, context)
        else:
            await update.effective_message.reply_text(
                "মেনু থেকে একটি অপশন বেছে নিন।",
                reply_markup=main_menu_keyboard(),
            )
