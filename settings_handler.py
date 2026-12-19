"""User settings handlers."""
from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from bot.keyboards.menus import main_menu_keyboard, settings_keyboard
from database.db import get_db


async def show_settings(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    row = await db.fetchone("SELECT * FROM user_settings WHERE user_id = ?", (user["id"],))
    if not row:
        await db.execute("INSERT INTO user_settings (user_id) VALUES (?)", (user["id"],))
        await db.commit()
        row = await db.fetchone("SELECT * FROM user_settings WHERE user_id = ?", (user["id"],))
    await update.effective_message.reply_text(
        "⚙️ *সেটিংস*\nটগল করতে বোতাম চাপুন।",
        parse_mode="Markdown",
        reply_markup=settings_keyboard(row),
    )


async def settings_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    parts = (query.data or "").split(":")
    if len(parts) < 3 or parts[1] != "toggle":
        return
    field = parts[2]
    allowed = {"daily_reminder", "tts_enabled", "show_harakat", "show_english"}
    if field not in allowed:
        return
    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    await db.execute(
        f"UPDATE user_settings SET {field} = 1 - {field}, updated_at = datetime('now') WHERE user_id = ?",
        (user["id"],),
    )
    await db.commit()
    row = await db.fetchone("SELECT * FROM user_settings WHERE user_id = ?", (user["id"],))
    await query.message.edit_reply_markup(reply_markup=settings_keyboard(row))
