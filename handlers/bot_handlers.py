import logging
import tempfile
import uuid
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from telegram import (
    InlineKeyboardButton, InlineKeyboardMarkup, InputFile, ReplyKeyboardMarkup, Update,
)
from telegram.ext import ContextTypes

from services.assessment import assess_transcription
from services.callbacks import parse_callback
from services.vocabulary_engine import answer_matches, create_quiz
from config import is_authorized

logger = logging.getLogger(__name__)
MENU = [
    ["📚 আজকের পাঠ", "🔤 Vocabulary Master"],
    ["🧩 Sentence Structure", "🗣️ Spoken Arabic"],
    ["🎧 Listening Practice", "🎤 Speaking Practice"],
    ["🤖 AI Arabic Tutor", "🎭 Qatar Roleplay"],
    ["🔁 Vocabulary Revision", "📝 Quiz & Test"],
    ["📊 My Progress", "🚨 Emergency Arabic"],
    ["⚙️ Settings"],
]
MENU_ACTIONS = {
    "📚 আজকের পাঠ": "today", "🔤 Vocabulary Master": "vocabulary",
    "🧩 Sentence Structure": "grammar", "🗣️ Spoken Arabic": "spoken",
    "🎧 Listening Practice": "listening", "🎤 Speaking Practice": "speak",
    "🤖 AI Arabic Tutor": "tutor", "🎭 Qatar Roleplay": "roleplay",
    "🔁 Vocabulary Revision": "revision", "📝 Quiz & Test": "quiz",
    "📊 My Progress": "progress", "🚨 Emergency Arabic": "emergency",
    "⚙️ Settings": "settings",
}
SECTION_KEYS = [
    "objectives", "new_vocabulary", "expressions", "sentence_structure", "grammar",
    "listening", "speaking", "reading", "writing", "vocabulary_quiz",
    "grammar_quiz", "revision", "homework",
]
SECTION_TITLES = [
    "🎯 লক্ষ্য", "🔤 নতুন শব্দ", "🗣️ ব্যবহারযোগ্য অভিব্যক্তি", "🧩 বাক্যের গঠন",
    "📘 ব্যাকরণ", "🎧 শোনা", "🎤 বলা", "📖 পড়া", "✍️ লেখা",
    "📝 শব্দ পরীক্ষা", "🧠 ব্যাকরণ পরীক্ষা", "🔁 পুনরাবৃত্তি", "🏠 বাড়ির কাজ",
]
QUIZ_MODES = [
    ("আরবি → বাংলা", "ar_bn"), ("বাংলা → আরবি", "bn_ar"),
    ("উচ্চারণ", "pronunciation"), ("বাংলা বাক্য → আরবি", "sentence"),
    ("শূন্যস্থান", "missing"), ("বহুনির্বাচনী", "multiple_choice"),
    ("শব্দ মেলানো", "match"), ("শুনে অর্থ", "listen"),
    ("পরিস্থিতি", "situation"), ("নিজে বাক্য গড়ি", "construct"),
    ("Gulf না Fusha", "dialect"), ("দ্রুত পরীক্ষা", "quick"),
]


def _db(context: ContextTypes.DEFAULT_TYPE):
    return context.application.bot_data["db"]


def _settings(context: ContextTypes.DEFAULT_TYPE):
    return context.application.bot_data["settings"]


def _today(context: ContextTypes.DEFAULT_TYPE) -> date:
    return datetime.now(ZoneInfo(_settings(context).timezone)).date()


async def _authorized(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user = update.effective_user
    allowed = _settings(context).allowed_user_id
    chat = update.effective_chat
    if is_authorized(user.id if user else None, allowed) and chat and chat.type == "private":
        return True
    if update.callback_query:
        await update.callback_query.answer("এই ব্যক্তিগত বট ব্যবহারের অনুমতি নেই।", show_alert=True)
    elif update.effective_message:
        await update.effective_message.reply_text("এই ব্যক্তিগত বট ব্যবহারের অনুমতি নেই।")
    return False


def _main_markup() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(MENU, resize_keyboard=True)


def _nav_markup(day: int, step: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("➡️ পরের ধাপ", callback_data=f"lesson|next|{day}|{step}"),
        InlineKeyboardButton("⏸️ পরে চালাব", callback_data="menu|today"),
    ]])


async def _ensure_user(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user_id = update.effective_user.id
    settings = _settings(context)
    _db(context).ensure_user(user_id, settings.daily_word_target, 45, settings.timezone)
    return user_id


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _authorized(update, context):
        return
    user_id = await _ensure_user(update, context)
    day = _db(context).current_day(user_id)
    await update.effective_message.reply_text(
        "আসসালামু আলাইকুম! এটি আপনার ব্যক্তিগত বাংলা-ভিত্তিক আরবি টিউটর।\n"
        "৪৫ দিনে fluency-এর প্রতিশ্রুতি নয়—লক্ষ্য হলো Qatar-এর দৈনন্দিন ও কর্মক্ষেত্রের "
        "যোগাযোগে বাস্তব উন্নতি। Gulf/Qatari ও Fusha প্রতিটি জায়গায় আলাদা label করা আছে।\n"
        f"আপনার বর্তমান পাঠ: {f'দিন {day}' if day <= 45 else 'সব ৪৫ দিনের পাঠ শেষ'}।",
        reply_markup=_main_markup(),
    )


async def today(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int | None = None) -> None:
    if user_id is None:
        if not await _authorized(update, context):
            return
        user_id = await _ensure_user(update, context)
    db = _db(context)
    day = db.current_day(user_id)
    if day > 45:
        progress = db.progress(user_id)
        await update.effective_message.reply_text(
            f"সব ৪৫টি পাঠ সম্পন্ন। আপনার রেকর্ডে {progress['lessons_completed']}টি পাঠ সম্পন্ন। "
            "এখন vocabulary revision চালিয়ে যান।",
            reply_markup=_main_markup(),
        )
        return
    lesson = db.lesson(day)
    progress = db.lesson_progress(user_id, day)
    await show_lesson(update, context, user_id, lesson, progress["current_step"])


async def show_lesson(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int,
                      lesson: dict, step: int) -> None:
    key = SECTION_KEYS[step]
    title = SECTION_TITLES[step]
    if key == "new_vocabulary":
        cards = lesson[key]
        details = []
        for card in cards:
            details.append(
                f"• {card['arabic']} — {card['meaning_bn']}\n"
                f"  উচ্চারণ: {card['pronunciation_bn']} | {card['language_type']}\n"
                f"  English: {card['meaning_en']}\n"
                f"  উদাহরণ: {card['example_ar']} ({card['example_bn']})"
            )
        body = "\n".join(details)
        step_text = f"আজকের লক্ষ্য {len(cards)}টি পাঠ-শব্দ। কার্ড দেখা মানে mastered নয়—পরীক্ষায় মনে করতে হবে।"
    elif key == "expressions":
        body = "\n\n".join(
            f"{item['arabic']}\nউচ্চারণ: {item['pronunciation_bn']}\nঅর্থ: {item['meaning_bn']}\n"
            f"ধরন: {item['language_type']}\nব্যবহার: {item['usage_bn']}"
            for item in lesson[key]
        )
        step_text = ""
    else:
        body, step_text = lesson[key], ""
    study_minutes = _db(context).settings(user_id).get("study_minutes", 45)
    step_minutes = max(2, round(study_minutes / len(SECTION_KEYS)))
    await update.effective_message.reply_text(
        f"📅 দিন {lesson['day']}/45 · {lesson['module']}\n{lesson['title']}\n"
        f"⏱️ দৈনিক লক্ষ্য {study_minutes} মিনিট · এই ধাপে প্রায় {step_minutes} মিনিট\n"
        f"{title}\n\n{body}" + (f"\n\n{step_text}" if step_text else ""),
        reply_markup=_nav_markup(lesson["day"], step),
    )
    if key == "vocabulary_quiz":
        await send_quiz(context, update.effective_chat.id, user_id, "mixed")
    elif key == "grammar_quiz":
        db = _db(context)
        db.save_state(user_id, "grammar_answer", {
            "day": lesson["day"], "expected": lesson["sentence_structure"],
        })
        await update.effective_message.reply_text(
            "নিজে একটি আরবি বাক্য লিখে পাঠান। উত্তরটি রেকর্ড হবে; "
            "Groq বন্ধ থাকলে স্বয়ংক্রিয় grammar score দেখানো হবে না।"
        )
    elif key == "homework":
        db = _db(context)
        report = db.daily_report(user_id, _today(context))
        score = (f"{report['vocabulary_correct']}/{report['vocabulary_total']} শব্দের সঠিক উত্তর"
                 if report["vocabulary_total"] else "আজ এখনো কোনো শব্দ-পরীক্ষার উত্তর নেই")
        await update.effective_message.reply_text(f"📊 আজকের রেকর্ড করা ফল: {score}")


async def advance_lesson(update: Update, context: ContextTypes.DEFAULT_TYPE, day: int, step: int) -> None:
    query = update.callback_query
    user_id = query.from_user.id
    db = _db(context)
    lesson = db.lesson(day)
    if lesson is None or step >= len(SECTION_KEYS):
        await query.answer("এই পাঠের ধাপ পাওয়া যায়নি.", show_alert=True)
        return
    next_step = step + 1
    completed = next_step >= len(SECTION_KEYS)
    report = db.daily_report(user_id, _today(context))
    score = (
        report["vocabulary_correct"] / report["vocabulary_total"]
        if report["vocabulary_total"] else None
    )
    db.advance_lesson(user_id, day, 0 if completed else next_step, completed)
    if completed:
        db.mark_lesson_activity(user_id, day, _today(context))
        with db.connect() as conn:
            conn.execute("UPDATE lesson_progress SET score=? WHERE user_id=? AND lesson_day=?",
                         (score, user_id, day))
        await query.answer("পাঠ সম্পন্ন হিসেবে সংরক্ষিত।")
        await query.message.reply_text(
            f"দিন {day} সম্পন্ন। আজকের শব্দ-পরীক্ষা: "
            f"{report['vocabulary_correct']}/{report['vocabulary_total']} "
            f"({ 'কোনো উত্তর নেই' if not report['vocabulary_total'] else 'রেকর্ড করা ফল' })।",
            reply_markup=_main_markup(),
        )
        return
    await query.answer()
    await show_lesson(update, context, user_id, lesson, next_step)


async def send_quiz(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int,
                    mode: str = "mixed", review: bool = False) -> None:
    db = context.application.bot_data["db"]
    cards = db.due_vocabulary(user_id, _today(context), limit=200) if review else db.vocabulary_for_user(user_id, limit=300)
    if review and not cards:
        await context.bot.send_message(chat_id, "এখন কোনো vocabulary review due নেই। আজকের পাঠের শব্দ শিখুন।")
        return
    quiz = create_quiz(cards, mode)
    if not quiz:
        await context.bot.send_message(chat_id, "এই quiz-এর জন্য vocabulary পাওয়া যায়নি।")
        return
    qid = uuid.uuid4().hex[:12]
    db.save_question(qid, user_id, quiz.vocabulary_id, quiz.mode, quiz.expected,
                     list(quiz.options), quiz.explanation)
    buttons = [[InlineKeyboardButton(option, callback_data=f"answer|{qid}|{index}")]
               for index, option in enumerate(quiz.options)]
    card = next((item for item in cards if item["id"] == quiz.vocabulary_id), None)
    if quiz.mode == "listen" and card:
        tts = context.application.bot_data["tts"]
        audio_path = await tts.synthesize(card["arabic"])
        if audio_path:
            try:
                with audio_path.open("rb") as audio:
                    await context.bot.send_audio(chat_id, audio=InputFile(audio), title="Arabic word")
            finally:
                audio_path.unlink(missing_ok=True)
        else:
            await context.bot.send_message(chat_id, "এই সেটিংসে TTS নেই; Listening audio পেতে TTS_PROVIDER=gtts সেট করুন।")
    await context.bot.send_message(
        chat_id, f"📝 {quiz.prompt}\n\nউত্তর বেছে নিন:", reply_markup=InlineKeyboardMarkup(buttons)
    )


async def answer_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE, qid: str, choice: int) -> None:
    query = update.callback_query
    user_id = query.from_user.id
    db = _db(context)
    question = db.question(qid, user_id)
    if not question or not 0 <= choice < len(question["options"]):
        await query.answer("প্রশ্নটির সময় শেষ বা এটি আপনার প্রশ্ন নয়।", show_alert=True)
        return
    answer = question["options"][choice]
    correct = answer_matches(answer, question["expected"])
    before = db.review_state(user_id, question["vocabulary_id"]) or {
        "repetitions": 0, "ease_factor": 2.5, "interval_days": 0,
    }
    today = _today(context)
    db.record_answer(user_id, question["vocabulary_id"], question["mode"], answer, correct,
                     today=today)
    db.save_state(user_id, f"rating_{qid}", {
        "vocabulary_id": question["vocabulary_id"], "before": before, "today": today.isoformat(),
    })
    db.delete_question(qid, user_id)
    await query.answer("সঠিক!" if correct else "আবার চেষ্টা করুন")
    await query.edit_message_reply_markup(reply_markup=None)
    verdict = "✅ সঠিক উত্তর!" if correct else "❌ এবার ঠিক হয়নি। ভুল শব্দটি আবার review-তে যাবে।"
    await query.message.reply_text(
        f"{verdict}\nসঠিক উত্তর: {question['expected']}\n"
        f"ব্যাখ্যা (বাংলা): {question['explanation']}"
    )
    ratings = ([
        InlineKeyboardButton("Again", callback_data=f"rating|{qid}|again"),
        InlineKeyboardButton("Hard", callback_data=f"rating|{qid}|hard"),
        InlineKeyboardButton("Good", callback_data=f"rating|{qid}|good"),
        InlineKeyboardButton("Easy", callback_data=f"rating|{qid}|easy"),
    ] if correct else [
        InlineKeyboardButton("Again", callback_data=f"rating|{qid}|again"),
    ])
    ratings.append(InlineKeyboardButton("পরের প্রশ্ন", callback_data=f"quiznext|{question['mode']}"))
    await query.message.reply_text(
        "স্মৃতি-রেটিং দিন; না দিলে সিস্টেম সঠিক/ভুল অনুযায়ী Good/Again রেখেছে:",
        reply_markup=InlineKeyboardMarkup([ratings]),
    )


async def vocabulary(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int | None = None) -> None:
    if user_id is None:
        if not await _authorized(update, context):
            return
        user_id = await _ensure_user(update, context)
    cards = _db(context).vocabulary_for_user(user_id, limit=100)
    if not cards:
        await update.effective_message.reply_text("শব্দভান্ডার এখনো তৈরি হয়নি।")
        return
    card = cards[0]
    await update.effective_message.reply_text(
        f"🔤 {card['arabic']}\nবাংলা উচ্চারণ: {card['pronunciation_bn']}\n"
        f"অর্থ: {card['meaning_bn']} ({card['meaning_en']})\n"
        f"ধরন: {card['language_type']} · বিভাগ: {card['category']}\n"
        f"উদাহরণ: {card['example_ar']}\nউচ্চারণ: {card['example_pronunciation_bn']}\n"
        f"অর্থ: {card['example_bn']}\nপ্রসঙ্গ: {card['context_bn']}\n"
        "দেখা হয়েছে—কিন্তু quiz-এ সফল recall না হওয়া পর্যন্ত mastered নয়।",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("📝 এই শব্দের পরীক্ষা", callback_data="quizmode|ar_bn"),
            InlineKeyboardButton("🔁 Revision", callback_data="menu|revision"),
        ]]),
    )


async def grammar(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int | None = None) -> None:
    if user_id is None:
        if not await _authorized(update, context):
            return
        user_id = await _ensure_user(update, context)
    day = _db(context).current_day(user_id)
    lesson = _db(context).lesson(min(day, 45))
    await update.effective_message.reply_text(
        f"🧩 দিন {lesson['day']} · {lesson['title']}\n"
        f"গঠন: {lesson['sentence_structure']}\n\n"
        f"ব্যাকরণ: {lesson['grammar']}\n\n"
        f"উদাহরণ: {lesson['expressions'][0]['arabic']}\n"
        f"বাংলা: {lesson['expressions'][0]['meaning_bn']}\n"
        f"Exercise: {lesson['grammar_quiz']}"
    )


async def progress(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int | None = None) -> None:
    if user_id is None:
        if not await _authorized(update, context):
            return
        user_id = await _ensure_user(update, context)
    stats = _db(context).progress(user_id, _today(context))
    accuracy = (
        f"{stats['quiz_correct']}/{stats['quiz_total']} ({stats['quiz_correct'] / stats['quiz_total']:.0%})"
        if stats["quiz_total"] else "এখনো quiz attempt নেই"
    )
    await update.effective_message.reply_text(
        f"📊 আপনার রেকর্ড করা অগ্রগতি\n"
        f"সম্পন্ন পাঠ: {stats['lessons_completed']}/45\n"
        f"Quiz-এ চেষ্টা করা শব্দ: {stats['vocabulary_seen']}\n"
        f"Spaced recall-এ mastered: {stats['vocabulary_mastered']}\n"
        f"Due revision: {stats['due']}\n"
        f"অধ্যয়নের ধারাবাহিকতা: {stats['streak']} দিন\n"
        f"Quiz সঠিক উত্তর: {accuracy}",
        reply_markup=_main_markup(),
    )


async def spoken(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int) -> None:
    day = _db(context).current_day(user_id)
    lesson = _db(context).lesson(min(day, 45))
    expression = lesson["expressions"][0]
    await update.effective_message.reply_text(
        f"{expression['language_type']}\n{expression['arabic']}\n"
        f"উচ্চারণ: {expression['pronunciation_bn']}\nঅর্থ: {expression['meaning_bn']}\n"
        f"ব্যবহার: {expression['usage_bn']}"
    )
    await send_audio(context, update.effective_chat.id, expression["arabic"])


async def send_audio(context: ContextTypes.DEFAULT_TYPE, chat_id: int, text: str) -> None:
    path = await context.application.bot_data["tts"].synthesize(text)
    if not path:
        await context.bot.send_message(
            chat_id, "Audio synthesis চালু নেই। কনফিগার করতে TTS_PROVIDER=gtts দিন।"
        )
        return
    try:
        with path.open("rb") as audio:
            await context.bot.send_audio(chat_id, audio=InputFile(audio), title="Arabic pronunciation")
    finally:
        path.unlink(missing_ok=True)


async def voice_practice(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int) -> None:
    day = _db(context).current_day(user_id)
    lesson = _db(context).lesson(min(day, 45))
    expression = lesson["expressions"][0]
    _db(context).save_state(user_id, "voice_expected", {
        "arabic": expression["arabic"], "meaning_bn": expression["meaning_bn"],
    })
    await update.effective_message.reply_text(
        f"এই বাক্যটি বলে voice message পাঠান:\n{expression['arabic']}\n"
        f"অর্থ: {expression['meaning_bn']}\n"
        "Transcription দিয়ে কথাটি বোঝা হয়েছে কি দেখা হবে; এটি উচ্চারণের নির্ভুলতা মাপে না।"
    )


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _authorized(update, context):
        return
    user_id = await _ensure_user(update, context)
    expected = _db(context).get_state(user_id, "voice_expected")
    if not expected:
        await update.effective_message.reply_text("আগে /speak চাপুন, তারপর আরবি বাক্যটি বলুন।")
        return
    voice = update.effective_message.voice
    if voice.file_size and voice.file_size > 20 * 1024 * 1024:
        await update.effective_message.reply_text("ভয়েস ফাইল ২০ MB-এর বেশি; ছোট recording পাঠান।")
        return
    try:
        remote = await context.bot.get_file(voice.file_id)
        content = await remote.download_as_bytearray()
        transcript, confidence = await context.application.bot_data["speech"].transcribe_voice(
            "voice.ogg", bytes(content)
        )
    except Exception as exc:
        logger.warning("Voice transcription unavailable: %s", exc)
        await update.effective_message.reply_text(
            "ভয়েস transcription এখন পাওয়া যাচ্ছে না। Groq key/model বা সংযোগ যাচাই করুন; "
            "পাঠগুলো offline-এ চালিয়ে যেতে পারবেন।"
        )
        return
    result = assess_transcription(transcript, expected["arabic"])
    _db(context).add_speaking_practice(user_id, _today(context))
    if not transcript or result["status"] == "repeat" or (confidence is not None and confidence < -1.5):
        await update.effective_message.reply_text(
            "🎤 রেকর্ডিংটি নির্ভরযোগ্যভাবে transcribe হয়নি—দয়া করে একটু ধীরে আবার বলুন। "
            "এটিকে ভুল উচ্চারণ হিসেবে গণ্য করা হয়নি।"
        )
        return
    accepted = result["status"] == "review"
    status = "Transcription-এ প্রত্যাশিত বাক্যের সঙ্গে মিল আছে।" if accepted else \
        "Transcription-এ পার্থক্য আছে; শব্দ/বাক্য আবার অনুশীলন করুন।"
    await update.effective_message.reply_text(
        f"সিস্টেম যা বুঝেছে: {transcript}\nপ্রত্যাশিত বাক্য: {expected['arabic']}\n"
        f"সংশোধিত/প্রত্যাশিত বাক্য: {expected['arabic']}\nবাংলা অর্থ: {expected['meaning_bn']}\n"
        f"{status}\nএটি ASR text comparison—pronunciation score নয়।"
    )
    _db(context).save_state(user_id, "voice_expected", None)


async def begin_roleplay(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int,
                         scenario_id: str | None = None) -> None:
    scenarios = context.application.bot_data["scenarios"]
    if scenario_id is None:
        rows = [[InlineKeyboardButton(item["title"], callback_data=f"roleplay|{item['id']}")]
                for item in scenarios]
        await update.effective_message.reply_text("একটি Qatar পরিস্থিতি বেছে নিন:",
                                                  reply_markup=InlineKeyboardMarkup(rows))
        return
    scenario = next((item for item in scenarios if item["id"] == scenario_id), None)
    if not scenario:
        await update.effective_message.reply_text("এই roleplay পাওয়া যায়নি।")
        return
    _db(context).save_state(user_id, "roleplay", {"scenario": scenario_id, "turn": 1})
    _db(context).save_conversation(user_id, scenario_id, "assistant", scenario["opening"])
    await update.effective_message.reply_text(
        f"🎭 {scenario['title']}\nলক্ষ্য: {scenario['goal']}\n\n"
        f"অন্য পক্ষ: {scenario['opening']}\nএবার আরবিতে আপনার এক পালার উত্তর দিন।",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("সমাপ্ত", callback_data="roleplay|stop")
        ]]),
    )


async def roleplay_turn(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int,
                        message: str) -> None:
    state = _db(context).get_state(user_id, "roleplay")
    if not state:
        return
    scenario = next((item for item in context.application.bot_data["scenarios"]
                     if item["id"] == state["scenario"]), None)
    if not scenario:
        _db(context).save_state(user_id, "roleplay", None)
        return
    _db(context).save_conversation(user_id, scenario["id"], "user", message)
    prompt = (
        f"Roleplay: {scenario['title']}. Goal: {scenario['goal']}. "
        f"Learner replied: {message!r}. Give concise Bengali feedback, correct one important "
        f"mistake if any, give a natural labelled Gulf/Qatari or Fusha alternative, then speak "
        f"only the other person's next turn and wait. Do not claim dialect certainty."
    )
    await _respond_ai(update, context, user_id, prompt, scenario["id"],
                      fallback="আপনার উত্তরটি সংরক্ষিত হয়েছে। প্রয়োজনীয় শব্দ/phrase দেখে আবার চেষ্টা করুন; AI feedback এই মুহূর্তে অনুপলব্ধ।")
    state["turn"] += 1
    _db(context).save_state(user_id, "roleplay", state)
    _db(context).add_speaking_practice(user_id, _today(context))


async def _respond_ai(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int,
                      prompt: str, scenario: str, fallback: str | None = None) -> None:
    db = _db(context)
    history = db.conversation(user_id, scenario)
    try:
        response = await context.application.bot_data["groq"].ask(prompt, history)
    except Exception as exc:
        logger.warning("Groq tutor unavailable: %s", exc)
        response = fallback or (
            "AI tutor এই মুহূর্তে অনুপলব্ধ।\n"
            "পাঠ/quiz/revision offline-এ কাজ করে। বর্তমান lesson-এর phrase দিয়ে নিজে অনুশীলন করুন।"
        )
    db.save_conversation(user_id, scenario, "user", prompt)
    db.save_conversation(user_id, scenario, "assistant", response)
    await update.effective_message.reply_text(response)


async def tutor_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int) -> None:
    _db(context).save_state(user_id, "mode", {"name": "tutor"})
    await update.effective_message.reply_text("বাংলায় প্রশ্ন লিখুন; আরবি বাক্য গঠন/সংশোধনও চাইতে পারেন।")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _authorized(update, context):
        return
    user_id = await _ensure_user(update, context)
    message = update.effective_message.text.strip()
    if message in MENU_ACTIONS:
        await menu_action(update, context, user_id, MENU_ACTIONS[message])
        return
    state = _db(context).get_state(user_id, "roleplay")
    if state:
        await roleplay_turn(update, context, user_id, message)
        return
    grammar_state = _db(context).get_state(user_id, "grammar_answer")
    if grammar_state:
        _db(context).record_text_attempt(user_id, "grammar", message, _today(context))
        _db(context).save_state(user_id, "grammar_answer", None)
        day_lesson = _db(context).lesson(grammar_state["day"])
        await _respond_ai(
            update, context, user_id,
            f"Evaluate this beginner Arabic sentence for grammar/meaning in Bengali. "
            f"Target structure: {grammar_state['expected']}. Student answer: {message!r}. "
            "Do not overstate dialect correctness. Explain one correction and provide one practice prompt.",
            f"grammar:{grammar_state['day']}",
            fallback=f"আপনার উত্তর রেকর্ড করেছি, কিন্তু AI grammar evaluator পাওয়া যাচ্ছে না।\n"
                     f"পাঠের গঠন: {day_lesson['sentence_structure']}\n"
                     f"ব্যাকরণ: {day_lesson['grammar']}\n"
                     "তুলনা করে নিজে সংশোধন করুন; offline-এ এই উত্তরকে স্কোর করা হয়নি।",
        )
        return
    voice_expected = _db(context).get_state(user_id, "voice_expected")
    if voice_expected:
        response = voice_expected["arabic"]
        await update.effective_message.reply_text(
            f"আপনার পাঠানো লেখা: {message}\nপ্রত্যাশিত: {response}\n"
            "এটি typed text, voice message নয়; উচ্চারণ মূল্যায়ন করা হয়নি।"
        )
        return
    mode = _db(context).get_state(user_id, "mode")
    if mode and mode.get("name") == "tutor":
        day = min(_db(context).current_day(user_id), 45)
        lesson = _db(context).lesson(day)
        await _respond_ai(
            update, context, user_id,
            f"Current lesson: {lesson['title']}; grammar: {lesson['grammar']}. Learner asks: {message}",
            "tutor",
        )
        return
    await update.effective_message.reply_text(
        "কাজটি বেছে নিতে /help বা নিচের menu ব্যবহার করুন। AI প্রশ্নের জন্য 🤖 AI Arabic Tutor চাপুন।",
        reply_markup=_main_markup(),
    )


async def menu_action(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int,
                      action: str) -> None:
    if action == "today":
        await today(update, context, user_id)
    elif action == "vocabulary":
        await vocabulary(update, context, user_id)
    elif action == "grammar":
        await grammar(update, context, user_id)
    elif action == "spoken":
        await spoken(update, context, user_id)
    elif action == "speak":
        await voice_practice(update, context, user_id)
    elif action == "listening":
        await spoken(update, context, user_id)
    elif action == "tutor":
        await tutor_prompt(update, context, user_id)
    elif action == "roleplay":
        await begin_roleplay(update, context, user_id)
    elif action == "revision":
        await send_quiz(context, update.effective_chat.id, user_id, "mixed", review=True)
    elif action == "quiz":
        rows = [[InlineKeyboardButton(label, callback_data=f"quizmode|{mode}")]
                for label, mode in QUIZ_MODES]
        await update.effective_message.reply_text("Quiz mode বেছে নিন:",
                                                  reply_markup=InlineKeyboardMarkup(rows))
    elif action == "progress":
        await progress(update, context, user_id)
    elif action == "emergency":
        lesson = _db(context).lesson(43)
        await update.effective_message.reply_text(
            f"🚨 জরুরি বাক্য ({lesson['expressions'][0]['language_type']}):\n"
            f"{lesson['expressions'][0]['arabic']}\n"
            f"উচ্চারণ: {lesson['expressions'][0]['pronunciation_bn']}\n"
            f"অর্থ: {lesson['expressions'][0]['meaning_bn']}\n"
            "বাস্তব জরুরিতে Qatar-এর সরকারি জরুরি সেবায় যোগাযোগ করুন—এই bot জরুরি সেবার বিকল্প নয়।"
        )
    elif action == "settings":
        await settings_menu(update, context, user_id)


async def settings_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int) -> None:
    current = _db(context).settings(user_id)
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("শব্দ লক্ষ্য −", callback_data="setting|daily_word_target|minus"),
         InlineKeyboardButton(f"শব্দ/দিন: {current['daily_word_target']}", callback_data="noop"),
         InlineKeyboardButton("শব্দ লক্ষ্য +", callback_data="setting|daily_word_target|plus")],
        [InlineKeyboardButton("সময় −১০", callback_data="setting|study_minutes|minus"),
         InlineKeyboardButton(f"সময়: {current['study_minutes']} মিনিট", callback_data="noop"),
         InlineKeyboardButton("সময় +১০", callback_data="setting|study_minutes|plus")],
    ])
    await update.effective_message.reply_text(
        f"⚙️ দৈনিক লক্ষ্য: {current['daily_word_target']} শব্দ; "
        f"সময়: {current['study_minutes']} মিনিট; timezone: {current['timezone']}.",
        reply_markup=markup,
    )


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _authorized(update, context):
        return
    query = update.callback_query
    try:
        parts = parse_callback(query.data)
    except ValueError:
        await query.answer("এই বোতামের কাজ পাওয়া যায়নি।", show_alert=True)
        return
    user_id = query.from_user.id
    await _ensure_user(update, context)
    if parts[0] == "answer" and len(parts) == 3:
        await answer_quiz(update, context, parts[1], int(parts[2]))
    elif parts[0] == "rating" and len(parts) == 3:
        state_key = f"rating_{parts[1]}"
        pending = _db(context).get_state(user_id, state_key)
        if not pending:
            await query.answer("এই review rating আগেই জমা হয়েছে।", show_alert=True)
            return
        _db(context).apply_review_rating(
            user_id, pending["vocabulary_id"], pending["before"], parts[2],
            date.fromisoformat(pending["today"]),
        )
        _db(context).save_state(user_id, state_key, None)
        await query.answer(f"{parts[2].title()} রেটিং সংরক্ষিত।")
    elif parts[0] == "quiznext" and len(parts) == 2:
        await query.answer()
        await send_quiz(context, query.message.chat_id, user_id, parts[1])
    elif parts[0] == "quizmode" and len(parts) == 2:
        await query.answer()
        await send_quiz(context, query.message.chat_id, user_id, parts[1])
    elif parts[0] == "lesson" and len(parts) == 4 and parts[1] == "next":
        await advance_lesson(update, context, int(parts[2]), int(parts[3]))
    elif parts[0] == "menu" and len(parts) == 2:
        await query.answer()
        await menu_action(update, context, user_id, parts[1])
    elif parts[0] == "roleplay" and len(parts) == 2:
        await query.answer()
        if parts[1] == "stop":
            _db(context).save_state(user_id, "roleplay", None)
            await query.message.reply_text("Roleplay শেষ; আপনার উত্তরগুলো সংরক্ষিত হয়েছে।")
        else:
            await begin_roleplay(update, context, user_id, parts[1])
    elif parts[0] == "setting" and len(parts) == 3:
        current = _db(context).settings(user_id)
        field, operation = parts[1], parts[2]
        delta = (1 if operation == "plus" else -1) if field == "daily_word_target" else \
            (10 if operation == "plus" else -10)
        low, high = (1, 50) if field == "daily_word_target" else (10, 180)
        value = max(low, min(high, current[field] + delta))
        _db(context).update_setting(user_id, field, value)
        await query.answer("সেটিং সংরক্ষিত হয়েছে।")
        await settings_menu(update, context, user_id)
    elif parts[0] == "noop":
        await query.answer()
    else:
        await query.answer("এই বোতামের কাজ পাওয়া যায়নি।", show_alert=True)


async def listening_oral(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _authorized(update, context):
        return
    user_id = await _ensure_user(update, context)
    await spoken(update, context, user_id)


async def backup(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _authorized(update, context):
        return
    await _ensure_user(update, context)
    with tempfile.TemporaryDirectory(prefix="arabic-tutor-backup-") as directory:
        destination = Path(directory) / "arabic-tutor-backup.sqlite3"
        _db(context).backup(destination)
        with destination.open("rb") as stream:
            await update.effective_message.reply_document(
                document=InputFile(stream, filename=destination.name),
                caption="ব্যক্তিগত SQLite backup। নিরাপদ স্থানে রাখুন।",
            )


async def restore(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _authorized(update, context):
        return
    user_id = await _ensure_user(update, context)
    _db(context).save_state(user_id, "restore_upload", {"awaiting": True})
    await update.effective_message.reply_text(
        "নিজের আগের arabic-tutor-backup.sqlite3 ফাইলটি document হিসেবে পাঠান। "
        "বর্তমান ডেটা backup ফাইলে থাকা ডেটা দিয়ে প্রতিস্থাপিত হবে।"
    )


async def restore_document(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _authorized(update, context):
        return
    user_id = await _ensure_user(update, context)
    if not _db(context).get_state(user_id, "restore_upload"):
        await update.effective_message.reply_text("Restore file গ্রহণের আগে /restore চালান.")
        return
    document = update.effective_message.document
    if (not document or (document.file_size or 0) > 20 * 1024 * 1024
            or not (document.file_name or "").lower().endswith(".sqlite3")):
        await update.effective_message.reply_text("২০ MB-এর কম .sqlite3 backup document দিন.")
        return
    with tempfile.TemporaryDirectory(prefix="arabic-tutor-restore-") as directory:
        path = Path(directory) / "uploaded.sqlite3"
        remote = await context.bot.get_file(document.file_id)
        await remote.download_to_drive(custom_path=path)
        try:
            _db(context).restore(path)
        except (ValueError, OSError) as exc:
            await update.effective_message.reply_text(f"Backup restore হয়নি: {exc}")
            return
    _db(context).save_state(user_id, "restore_upload", None)
    await update.effective_message.reply_text("Backup restore হয়েছে। /progress দিয়ে ডেটা যাচাই করুন.")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _authorized(update, context):
        return
    await update.effective_message.reply_text(
        "কমান্ড:\n/start — শুরু\n/today — বর্তমান পাঠ চালু/চালিয়ে যান\n"
        "/vocabulary — শব্দ কার্ড\n/quiz — quiz mode\n/revision — due review\n"
        "/grammar — আজকের গঠন\n/speak — voice অনুশীলন\n/roleplay — Qatar পরিস্থিতি\n"
        "/progress — প্রকৃত অগ্রগতি\n/backup — SQLite backup\n/restore — backup পুনরুদ্ধার\n"
        "/settings — লক্ষ্য/সময়\n/tutor — Bengali AI tutor\n/help — সহায়তা",
        reply_markup=_main_markup(),
    )


async def tutor_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _authorized(update, context):
        return
    user_id = await _ensure_user(update, context)
    await tutor_prompt(update, context, user_id)


async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _authorized(update, context):
        return
    await settings_menu(update, context, await _ensure_user(update, context))


async def roleplay_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _authorized(update, context):
        return
    await begin_roleplay(update, context, await _ensure_user(update, context))


async def quiz_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _authorized(update, context):
        return
    await menu_action(update, context, await _ensure_user(update, context), "quiz")


async def revision_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _authorized(update, context):
        return
    await menu_action(update, context, await _ensure_user(update, context), "revision")


async def vocabulary_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await vocabulary(update, context)


async def today_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await today(update, context)


async def grammar_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await grammar(update, context)


async def progress_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await progress(update, context)


async def speak_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _authorized(update, context):
        return
    await voice_practice(update, context, await _ensure_user(update, context))


async def daily_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _authorized(update, context):
        return
    await handle_text(update, context)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    if context.error:
        logger.error(
            "Unhandled Telegram handler error",
            exc_info=(type(context.error), context.error, context.error.__traceback__),
        )
    if isinstance(update, Update) and update.effective_message:
        await update.effective_message.reply_text(
            "এই কাজটি সম্পন্ন করা যায়নি। আবার চেষ্টা করুন; পাঠ ও offline quiz চালু থাকবে।"
        )
