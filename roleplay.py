"""Roleplay conversation handlers."""
from __future__ import annotations

import json

from telegram import Update
from telegram.ext import ContextTypes

from bot.keyboards.menus import main_menu_keyboard, roleplay_scenarios_keyboard
from bot.states import conversation as st
from curriculum.roleplay_scenarios import get_scenario, list_scenarios
from database.db import get_db
from services.ai.coach_maya import get_coach


async def show_scenarios(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "🎭 *রোলপ্লে সিনারিও বেছে নিন*\n\n"
        "বাস্তব কাতারি পরিস্থিতিতে অনুশীলন করুন।",
        parse_mode="Markdown",
        reply_markup=roleplay_scenarios_keyboard(),
    )


async def roleplay_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    parts = (query.data or "").split(":")
    if len(parts) < 3 or parts[1] != "start":
        return
    sid = parts[2]
    scenario = get_scenario(sid)
    if not scenario:
        await query.message.reply_text("সিনারিও পাওয়া যায়নি।")
        return

    context.user_data[st.STATE] = st.S_ROLEPLAY
    context.user_data[st.ROLEPLAY_SCENARIO] = sid
    context.user_data[st.ROLEPLAY_HISTORY] = []
    context.user_data[st.ROLEPLAY_TURNS] = 0

    await query.message.reply_text(
        f"🎭 *{scenario['title_bn']}*\n\n"
        f"{scenario['desc_bn']}\n\n"
        f"শুরু (উদাহরণ): `{scenario['starter_ar']}`\n"
        f"_{scenario['starter_bn']}_\n\n"
        "আপনি আরবি বা বাংলায় উত্তর দিতে পারেন। শেষ করতে /cancel।",
        parse_mode="Markdown",
    )


async def handle_roleplay_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if context.user_data.get(st.STATE) != st.S_ROLEPLAY:
        return
    sid = context.user_data.get(st.ROLEPLAY_SCENARIO)
    scenario = get_scenario(sid or "")
    if not scenario:
        return

    db = get_db()
    user = await db.get_or_create_user(update.effective_user)
    user_msg = update.effective_message.text or ""
    history = context.user_data.get(st.ROLEPLAY_HISTORY) or []
    history.append({"role": "user", "content": user_msg})

    coach = get_coach()
    await update.effective_message.chat.send_action("typing")
    reply = await coach.roleplay_turn(
        user_id=user["id"],
        scenario=scenario["title_en"],
        scenario_desc_bn=scenario["desc_bn"],
        user_message=user_msg,
        history=history[:-1],
    )
    history.append({"role": "assistant", "content": reply})
    context.user_data[st.ROLEPLAY_HISTORY] = history[-12:]  # keep last turns
    turns = context.user_data.get(st.ROLEPLAY_TURNS, 0) + 1
    context.user_data[st.ROLEPLAY_TURNS] = turns

    await update.effective_message.reply_text(reply)

    if turns >= 8:
        await _end_roleplay(update, context, user["id"], scenario, history)


async def _end_roleplay(update, context, user_id, scenario, history):
    db = get_db()
    await db.execute(
        """
        INSERT INTO roleplay_sessions (user_id, scenario_id, scenario_title_bn, turns_json, completed_at)
        VALUES (?, ?, ?, ?, datetime('now'))
        """,
        (
            user_id,
            scenario["id"],
            scenario["title_bn"],
            json.dumps(history, ensure_ascii=False),
        ),
    )
    await db.commit()
    for k in (st.STATE, st.ROLEPLAY_SCENARIO, st.ROLEPLAY_HISTORY, st.ROLEPLAY_TURNS):
        context.user_data.pop(k, None)
    await update.effective_message.reply_text(
        f"✅ রোলপ্লে শেষ ({scenario['title_bn']})।\n"
        "ভুল ও নতুন শব্দ AI টিউটরে আলোচনা করতে পারেন।",
        reply_markup=main_menu_keyboard(),
    )
