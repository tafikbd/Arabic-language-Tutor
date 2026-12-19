"""AI Tutor (Coach Maya) handlers."""
from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from bot.keyboards.menus import main_menu_keyboard
from bot.states import conversation as st
from database.db import get_db
from services.ai.coach_maya import get_coach


async def start_tutor(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data[st.AI_MODE] = True
    context.user_data[st.STATE] = st.S_AI_TUTOR
    await update.effective_message.reply_text(
        "🤖 *কোচ মায়া* এখানে!\n\n"
        "আরবি ব্যাকরণ, শব্দ, বাক্য সংশোধন বা Gulf vs Fusha — যা খুশি জিজ্ঞাসা করুন।\n"
        "উদাহরণ:\n"
        "• «شكرا」 এর ব্যবহার বলো\n"
        "• এই বাক্য ঠিক করো: أنا يذهب السوق\n"
        "• কাতারিতে হ্যালো কীভাবে বলে?\n\n"
        "শেষ করতে /cancel লিখুন।",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )


async def handle_tutor_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.user_data.get(st.AI_MODE) and context.user_data.get(st.STATE) != st.S_AI_TUTOR:
        # Also handle writing practice via tutor
        if context.user_data.get(st.STATE) == st.S_WRITING:
            await _handle_writing(update, context)
            return
        return

    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    text = update.effective_message.text or ""
    coach = get_coach()
    context_info = {
        "current_day": user["current_day"],
    }
    await update.effective_message.chat.send_action("typing")
    reply = await coach.chat(user["id"], text, context=context_info)
    await update.effective_message.reply_text(reply)


async def _handle_writing(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    text = update.effective_message.text or ""
    coach = get_coach()
    await update.effective_message.chat.send_action("typing")
    reply = await coach.correct_sentence(user["id"], text)
    await update.effective_message.reply_text(reply)
    # stay in writing mode until cancel
