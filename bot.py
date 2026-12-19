import asyncio
import json
import logging
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from telegram.ext import (
    Application, CallbackQueryHandler, CommandHandler, MessageHandler, filters,
)

from config import Settings, load_dotenv
from database import TutorDatabase
from handlers import bot_handlers as handlers
from services.curriculum import load_curriculum
from services.groq_service import GroqTutor
from services.speech_service import SpeechService
from services.tts_service import TextToSpeech

BASE_DIR = Path(__file__).resolve().parent
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def build_application(settings: Settings | None = None) -> Application:
    settings = settings or Settings.from_env()
    if not settings.bot_token:
        raise RuntimeError("BOT_TOKEN is required.")
    if settings.allowed_user_id is None:
        raise RuntimeError("ALLOWED_USER_ID is required; this is a private single-learner bot.")
    ZoneInfo(settings.timezone)
    if settings.tts_provider not in {"none", "gtts"}:
        raise RuntimeError("TTS_PROVIDER must be 'none' or 'gtts'.")
    curriculum = load_curriculum(BASE_DIR / "data" / "curriculum.json")
    database_path = settings.database_path
    if not database_path.is_absolute():
        database_path = BASE_DIR / database_path
    database = TutorDatabase(database_path)
    database.initialize(curriculum)
    scenarios = json.loads((BASE_DIR / "data" / "scenarios.json").read_text(encoding="utf-8"))
    application = Application.builder().token(settings.bot_token).build()
    application.bot_data.update({
        "settings": settings,
        "db": database,
        "groq": GroqTutor(settings.groq_api_key, settings.groq_model),
        "speech": SpeechService(settings.groq_api_key, settings.whisper_model),
        "tts": TextToSpeech(settings.tts_provider),
        "scenarios": scenarios,
    })
    for command, callback in (
        ("start", handlers.start), ("today", handlers.today_command),
        ("vocabulary", handlers.vocabulary_command), ("quiz", handlers.quiz_command),
        ("revision", handlers.revision_command), ("grammar", handlers.grammar_command),
        ("speak", handlers.speak_command), ("roleplay", handlers.roleplay_command),
        ("progress", handlers.progress_command), ("backup", handlers.backup),
        ("restore", handlers.restore), ("settings", handlers.settings_command),
        ("tutor", handlers.tutor_command), ("help", handlers.help_command),
    ):
        application.add_handler(CommandHandler(command, callback))
    application.add_handler(CallbackQueryHandler(handlers.handle_callback))
    application.add_handler(MessageHandler(filters.VOICE, handlers.handle_voice))
    application.add_handler(MessageHandler(filters.Document.ALL, handlers.restore_document))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.daily_message))
    application.add_error_handler(handlers.error_handler)
    logger.info("Initialized private tutor with %d lessons and %d vocabulary cards.",
                database.lesson_count(), len(curriculum) * 4)
    return application


async def _health_server(port: int) -> asyncio.AbstractServer:
    async def respond(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            request = await asyncio.wait_for(reader.readline(), timeout=3)
            status, body = (b"200 OK", b"ok\n") if request.startswith(b"GET /health") else (
                b"404 Not Found", b"not found\n"
            )
            while await reader.readline() not in (b"\r\n", b"\n", b""):
                pass
            writer.write(
                b"HTTP/1.1 " + status + b"\r\nContent-Type: text/plain\r\nContent-Length: "
                + str(len(body)).encode() + b"\r\nConnection: close\r\n\r\n" + body
            )
            await writer.drain()
        except (asyncio.TimeoutError, ConnectionError):
            pass
        finally:
            writer.close()
            await writer.wait_closed()

    return await asyncio.start_server(respond, "0.0.0.0", port)


async def run() -> None:
    load_dotenv(BASE_DIR / ".env")
    settings = Settings.from_env()
    application = build_application(settings)
    port = int(os.getenv("PORT", "8080"))
    server = await _health_server(port)
    try:
        await application.initialize()
        await application.start()
        if application.updater is None:
            raise RuntimeError("Telegram updater is unavailable.")
        await application.updater.start_polling(allowed_updates=["message", "callback_query"])
        logger.info("Bot polling started; health endpoint listens on port %d.", port)
        await asyncio.Event().wait()
    finally:
        if application.updater and application.updater.running:
            await application.updater.stop()
        if application.running:
            await application.stop()
        await application.shutdown()
        server.close()
        await server.wait_closed()


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass
