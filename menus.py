"""Telegram inline and reply keyboards."""
from __future__ import annotations

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton("📚 আজকের পাঠ"), KeyboardButton("📖 শব্দভান্ডার")],
        [KeyboardButton("🧠 শব্দ কুইজ"), KeyboardButton("🔄 স্মার্ট রিভিশন")],
        [KeyboardButton("🗣️ কথা বলার অনুশীলন"), KeyboardButton("🎧 শোনার অনুশীলন")],
        [KeyboardButton("📄 পড়া"), KeyboardButton("✍️ লেখা")],
        [KeyboardButton("🤖 AI টিউটর"), KeyboardButton("🎭 রোলপ্লে")],
        [KeyboardButton("📊 আমার অগ্রগতি"), KeyboardButton("✅ দৈনিক টেস্ট")],
        [KeyboardButton("📅 সাপ্তাহিক টেস্ট"), KeyboardButton("⚙️ সেটিংস")],
    ]
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)


def back_keyboard(callback_data: str = "menu:main") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("⬅️ ফিরে যান", callback_data=callback_data)]]
    )


def lesson_nav_keyboard(day: int, has_next: bool = True) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton("✅ পাঠ সম্পন্ন", callback_data=f"lesson:complete:{day}")],
        [InlineKeyboardButton("🗣️ স্পিকিং প্র্যাকটিস", callback_data=f"lesson:speak:{day}")],
    ]
    nav = []
    if day > 1:
        nav.append(InlineKeyboardButton("⬅️ আগের দিন", callback_data=f"lesson:day:{day-1}"))
    if has_next and day < 45:
        nav.append(InlineKeyboardButton("পরের দিন ➡️", callback_data=f"lesson:day:{day+1}"))
    if nav:
        buttons.append(nav)
    buttons.append([InlineKeyboardButton("🏠 মেনু", callback_data="menu:main")])
    return InlineKeyboardMarkup(buttons)


def quiz_options_keyboard(options: list[str], q_index: int) -> InlineKeyboardMarkup:
    rows = []
    for i, opt in enumerate(options):
        rows.append(
            [InlineKeyboardButton(f"{i+1}. {opt}", callback_data=f"quiz:ans:{q_index}:{i}")]
        )
    rows.append([InlineKeyboardButton("⏭ স্কিপ", callback_data=f"quiz:skip:{q_index}")])
    rows.append([InlineKeyboardButton("🏠 মেনু", callback_data="menu:main")])
    return InlineKeyboardMarkup(rows)


def roleplay_scenarios_keyboard() -> InlineKeyboardMarkup:
    scenarios = [
        ("1", "নিজেকে পরিচয় করানো"),
        ("2", "কাতারে কারো সাথে দেখা"),
        ("3", "কেনাকাটা"),
        ("4", "খাবার অর্ডার"),
        ("5", "রাস্তা জিজ্ঞাসা"),
        ("6", "পরিবহন ব্যবহার"),
        ("7", "সুপারভাইজারের সাথে কথা"),
        ("8", "কর্মক্ষেত্র যোগাযোগ"),
        ("9", "সাহায্য চাওয়া"),
        ("10", "বাসস্থান সংক্রান্ত"),
        ("11", "ফোন কথোপকথন"),
        ("12", "দৈনন্দিন সামাজিক"),
        ("13", "জরুরি যোগাযোগ"),
    ]
    rows = [
        [InlineKeyboardButton(f"{sid}. {title}", callback_data=f"roleplay:start:{sid}")]
        for sid, title in scenarios
    ]
    rows.append([InlineKeyboardButton("🏠 মেনু", callback_data="menu:main")])
    return InlineKeyboardMarkup(rows)


def settings_keyboard(settings_row) -> InlineKeyboardMarkup:
    def flag(v):
        return "✅" if v else "❌"

    rows = [
        [
            InlineKeyboardButton(
                f"রিমাইন্ডার {flag(settings_row['daily_reminder'])}",
                callback_data="settings:toggle:daily_reminder",
            )
        ],
        [
            InlineKeyboardButton(
                f"TTS {flag(settings_row['tts_enabled'])}",
                callback_data="settings:toggle:tts_enabled",
            )
        ],
        [
            InlineKeyboardButton(
                f"হারাকাত দেখাও {flag(settings_row['show_harakat'])}",
                callback_data="settings:toggle:show_harakat",
            )
        ],
        [
            InlineKeyboardButton(
                f"ইংরেজি দেখাও {flag(settings_row['show_english'])}",
                callback_data="settings:toggle:show_english",
            )
        ],
        [InlineKeyboardButton("🏠 মেনু", callback_data="menu:main")],
    ]
    return InlineKeyboardMarkup(rows)


def confirm_keyboard(yes_data: str, no_data: str = "menu:main") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("✅ হ্যাঁ", callback_data=yes_data),
                InlineKeyboardButton("❌ না", callback_data=no_data),
            ]
        ]
    )


def vocab_actions_keyboard(vocab_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("⭐ ফেভারিট", callback_data=f"vocab:fav:{vocab_id}"),
                InlineKeyboardButton("❗ কঠিন", callback_data=f"vocab:hard:{vocab_id}"),
            ],
            [InlineKeyboardButton("🏠 মেনু", callback_data="menu:main")],
        ]
    )
