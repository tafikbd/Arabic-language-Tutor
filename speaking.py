"""Speaking and listening practice handlers."""
from __future__ import annotations

import logging
from pathlib import Path

from telegram import Update
from telegram.ext import ContextTypes

from bot.keyboards.menus import main_menu_keyboard
from bot.states import conversation as st
from curriculum.loader import get_lesson_for_day
from database.db import get_db
from services.ai.coach_maya import get_coach
from services.voice.whisper import get_whisper

logger = logging.getLogger(__name__)


async def start_speaking(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    day = user["current_day"] or 1
    lesson = get_lesson_for_day(day)
    prompt_ar = "السلام عليكم"
    expected = "السلام عليكم"
    if lesson:
        prompts = (lesson.get("content") or {}).get("speaking_prompts") or []
        if prompts:
            prompt_ar = prompts[0].get("ar", prompt_ar)
            expected = prompt_ar

    context.user_data[st.STATE] = st.S_SPEAKING
    context.user_data[st.WAITING_VOICE] = True
    context.user_data[st.SPEAKING_PROMPT] = prompt_ar
    context.user_data[st.SPEAKING_EXPECTED] = expected

    await update.effective_message.reply_text(
        f"🗣️ *কথা বলার অনুশীলন*\n\n"
        f"নিচের বাক্যটি বলে ভয়েস মেসেজ পাঠান:\n\n"
        f"`{prompt_ar}`\n\n"
        "টেলিগ্রামের মাইক্রোফোন আইকন ব্যবহার করুন।\n"
        "বাতিল: /cancel",
        parse_mode="Markdown",
    )


async def start_listening(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Listening practice — text-based comprehension when TTS not configured."""
    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    rows = await db.fetchall(
        "SELECT arabic, arabic_harakat, meaning_bn, example_ar FROM vocabulary WHERE example_ar IS NOT NULL LIMIT 5"
    )
    if not rows:
        await update.effective_message.reply_text(
            "শোনার অনুশীলনের জন্য শব্দ/বাক্য নেই। আগে পাঠ সম্পন্ন করুন।",
            reply_markup=main_menu_keyboard(),
        )
        return

    lines = [
        "🎧 *শোনার / বোঝার অনুশীলন*\n",
        "_TTS কনফিগার থাকলে অডিও বাজবে। এখন টেক্সট থেকে অনুশীলন:_\n",
    ]
    for i, r in enumerate(rows, 1):
        ar = r["arabic_harakat"] or r["arabic"]
        lines.append(f"{i}. `{ar}`")
        if r["example_ar"]:
            lines.append(f"   বাক্য: {r['example_ar']}")
        lines.append(f"   অর্থ (লুকান): ||{r['meaning_bn']}||\n")

    lines.append(
        "টিপস: বাক্যগুলো জোরে পড়ুন। Gulf ও Fusha আলাদা করে চিনুন।\n"
        "AI টিউটরে «এই বাক্যের অর্থ বলো» বলে অনুশীলন করতে পারেন।"
    )
    await update.effective_message.reply_text(
        "\n".join(lines),
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.user_data.get(st.WAITING_VOICE) and context.user_data.get(st.STATE) != st.S_SPEAKING:
        await update.effective_message.reply_text(
            "স্পিকিং অনুশীলন শুরু করতে মেনু থেকে «কথা বলার অনুশীলন» বেছে নিন।"
        )
        return

    voice = update.effective_message.voice or update.effective_message.audio
    if not voice:
        return

    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    expected = context.user_data.get(st.SPEAKING_EXPECTED, "")

    await update.effective_message.chat.send_action("typing")
    try:
        file = await context.bot.get_file(voice.file_id)
        data = bytes(await file.download_as_bytearray())
        whisper = get_whisper()
        transcript = await whisper.transcribe_bytes(data, filename="voice.ogg", language="ar")
    except Exception as e:
        logger.exception("Voice handling failed")
        await update.effective_message.reply_text(
            f"ভয়েস প্রসেস করা যায়নি: {type(e).__name__}\n"
            "API কী ও নেটওয়ার্ক পরীক্ষা করুন।"
        )
        return

    # Compare roughly + AI feedback
    coach = get_coach()
    feedback_prompt = (
        f"শিক্ষার্থী এই আরবি বলতে চেয়েছিল: «{expected}»\n"
        f"Whisper ট্রান্সক্রিপ্ট: «{transcript}»\n\n"
        "বাংলায় সংক্ষেপে বলো:\n"
        "1) কতটা কাছাকাছি\n"
        "2) কোন শব্দ বাদ/ভুল\n"
        "3) সঠিক বাক্য\n"
        "4) উৎসাহব্যঞ্জক টিপস\n"
        "ধ্বনিতাত্ত্বিক স্কোর দাবি করো না — শুধু শব্দ ও বাক্য স্তরের তুলনা।"
    )
    try:
        feedback = await coach.chat(user["id"], feedback_prompt)
    except Exception:
        feedback = f"ট্রান্সক্রিপ্ট: {transcript}\nলক্ষ্য: {expected}"

    await db.execute(
        """
        INSERT INTO speaking_practice (user_id, prompt_ar, expected_ar, transcript, feedback_bn, audio_file_id)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            user["id"],
            context.user_data.get(st.SPEAKING_PROMPT),
            expected,
            transcript,
            feedback,
            voice.file_id,
        ),
    )
    await db.commit()

    await update.effective_message.reply_text(
        f"📝 *ট্রান্সক্রিপ্ট:* {transcript}\n\n{feedback}",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )
    context.user_data[st.WAITING_VOICE] = False
    context.user_data.pop(st.STATE, None)
