"""Progress dashboard handler."""
from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from bot.keyboards.menus import main_menu_keyboard
from database.db import get_db
from progress.tracker import get_dashboard, format_dashboard_bn, update_streak


async def show_progress(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    await update_streak(user["id"])
    data = await get_dashboard(user["id"])
    text = format_dashboard_bn(data)
    # Recommendation
    day = data.get("current_day", 1)
    text += f"\n💡 *পরবর্তী পরামর্শ:* দিন {day} এর পাঠ সম্পন্ন করুন"
    if data.get("due_for_review", 0) > 0:
        text += f" এবং {data['due_for_review']} টি শব্দ রিভিউ করুন।"
    else:
        text += "।"
    await update.effective_message.reply_text(
        text,
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )
