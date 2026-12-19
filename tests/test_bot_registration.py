import tempfile
import unittest
from pathlib import Path

from telegram.ext import CallbackQueryHandler, CommandHandler, MessageHandler

from bot import build_application
from config import Settings


class BotRegistrationTests(unittest.TestCase):
    def test_application_registers_private_learning_flows(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(
                bot_token="test",
                groq_api_key="",
                groq_model="test-model",
                whisper_model="test-whisper",
                allowed_user_id=123,
                timezone="Asia/Dhaka",
                database_path=Path(directory) / "tutor.sqlite3",
                tts_provider="none",
                daily_word_target=15,
            )
            application = build_application(settings)
            handlers = [handler for group in application.handlers.values() for handler in group]
            command_names = {
                name
                for handler in handlers if isinstance(handler, CommandHandler)
                for name in handler.commands
            }
            self.assertTrue({
                "start", "today", "vocabulary", "quiz", "revision", "grammar",
                "speak", "roleplay", "progress", "backup", "restore", "settings", "help",
            } <= command_names)
            self.assertTrue(any(isinstance(handler, CallbackQueryHandler) for handler in handlers))
            self.assertGreaterEqual(
                sum(isinstance(handler, MessageHandler) for handler in handlers), 3
            )
            self.assertEqual(45, application.bot_data["db"].lesson_count())
