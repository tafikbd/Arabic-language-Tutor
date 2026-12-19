"""Qatar Arabic AI Tutor — Telegram Bot entry point."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

# Ensure project root on path
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from config.settings import get_settings
from database.db import init_db
from curriculum.loader import seed_all_available_lessons

from bot.handlers.start import start_command, help_command, cancel_command, text_router, menu_callback
from bot.handlers.lessons import lesson_callback
from bot.handlers.quiz_handler import quiz_callback, handle_quiz_text
from bot.handlers.vocabulary import vocab_callback
from bot.handlers.roleplay import roleplay_callback, handle_roleplay_message
from bot.handlers.tutor import handle_tutor_message
from bot.handlers.speaking import handle_voice
from bot.handlers.settings_handler import settings_callback

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("qatar_arabic_tutor")


async def post_init(application: Application) -> None:
    db = await init_db()
    n = await seed_all_available_lessons()
    logger.info("Database ready. Seeded %s lessons.", n)


async def post_shutdown(application: Application) -> None:
    from database.db import get_db
    await get_db().close()
    logger.info("Shutdown complete.")


def build_app() -> Application:
    settings = get_settings()
    app = (
        Application.builder()
        .token(settings.telegram_bot_token)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    # Commands
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("cancel", cancel_command))

    # Callbacks
    app.add_handler(CallbackQueryHandler(menu_callback, pattern=r"^menu:"))
    app.add_handler(CallbackQueryHandler(lesson_callback, pattern=r"^lesson:"))
    app.add_handler(CallbackQueryHandler(quiz_callback, pattern=r"^quiz:"))
    app.add_handler(CallbackQueryHandler(vocab_callback, pattern=r"^vocab:"))
    app.add_handler(CallbackQueryHandler(roleplay_callback, pattern=r"^roleplay:"))
    app.add_handler(CallbackQueryHandler(settings_callback, pattern=r"^settings:"))

    # Voice
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, handle_voice))

    # Text messages — ordered: quiz free-text, roleplay, tutor, then menu router
    async def text_dispatch(update, context):
        if await handle_quiz_text(update, context):
            return
        state = context.user_data.get("state")
        if state == "roleplay":
            await handle_roleplay_message(update, context)
            return
        if context.user_data.get("ai_mode") or state in ("ai_tutor", "writing"):
            await handle_tutor_message(update, context)
            return
        await text_router(update, context)

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_dispatch))

    return app


def main() -> None:
    settings = get_settings()
    logging.getLogger().setLevel(settings.log_level)
    app = build_app()

    if settings.is_webhook:
        logger.info("Starting webhook on port %s", settings.port)
        app.run_webhook(
            listen="0.0.0.0",
            port=settings.port,
            url_path=settings.telegram_bot_token,
            webhook_url=f"{settings.webhook_url.rstrip('/')}/{settings.telegram_bot_token}",
            secret_token=settings.secret_token or None,
        )
    else:
        logger.info("Starting polling...")
        app.run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()
