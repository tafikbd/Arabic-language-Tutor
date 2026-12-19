"""Optional group features — isolated from private user progress."""
from __future__ import annotations

import random
from telegram import Update
from telegram.ext import ContextTypes

from database.db import get_db


async def word_of_the_day_group(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Post a random vocabulary item to the group (no personal data)."""
    if not update.effective_chat or update.effective_chat.type == "private":
        await update.effective_message.reply_text("এই কমান্ড গ্রুপে ব্যবহার করুন।")
        return
    db = get_db()
    rows = await db.fetchall(
        "SELECT arabic, arabic_harakat, transliteration_bn, meaning_bn, gulf_variant, fusha_variant "
        "FROM vocabulary WHERE is_active = 1 ORDER BY RANDOM() LIMIT 1"
    )
    if not rows:
        await update.effective_message.reply_text("শব্দভান্ডার খালি।")
        return
    r = rows[0]
    ar = r["arabic_harakat"] or r["arabic"]
    text = (
        f"📅 *আজকের শব্দ (Word of the Day)*\n\n"
        f"*{ar}*\n"
        f"উচ্চারণ: {r['transliteration_bn'] or '—'}\n"
        f"অর্থ: {r['meaning_bn']}\n"
    )
    if r["gulf_variant"] or r["fusha_variant"]:
        text += f"Gulf: {r['gulf_variant'] or '—'} | Fusha: {r['fusha_variant'] or '—'}\n"
    await update.effective_message.reply_text(text, parse_mode="Markdown")
