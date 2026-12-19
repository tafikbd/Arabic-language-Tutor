import asyncio
import unittest

from config import is_authorized
from services.assessment import assess_transcription
from services.callbacks import parse_callback
from services.groq_service import GroqTutor
from services.speech_service import SpeechService


class IntegrationUnitTests(unittest.TestCase):
    def test_authorization_requires_exact_configured_private_user(self):
        self.assertTrue(is_authorized(123, 123))
        self.assertFalse(is_authorized(123, 456))
        self.assertFalse(is_authorized(123, None))
        self.assertFalse(is_authorized(None, 123))

    def test_registered_callback_shapes_parse_and_invalid_shapes_reject(self):
        self.assertEqual(["lesson", "next", "1", "0"], parse_callback("lesson|next|1|0"))
        self.assertEqual(["quizmode", "dialect"], parse_callback("quizmode|dialect"))
        self.assertEqual(["rating", "abcdef012345", "again"], parse_callback("rating|abcdef012345|again"))
        with self.assertRaises(ValueError):
            parse_callback("menu|export-all-data")
        with self.assertRaises(ValueError):
            parse_callback("lesson|next|99|99")

    def test_voice_text_assessment_never_calls_it_pronunciation_scoring(self):
        self.assertEqual("repeat", assess_transcription("", "السلام عليكم")["status"])
        self.assertEqual("review", assess_transcription("السلام عليكم", "السلام عليكم")["status"])
        self.assertEqual("retry", assess_transcription("وداعا", "السلام عليكم")["status"])

    def test_groq_without_key_fails_explicitly(self):
        with self.assertRaisesRegex(RuntimeError, "GROQ_API_KEY"):
            asyncio.run(GroqTutor("", "model").ask("question"))

    def test_speech_without_key_fails_explicitly(self):
        with self.assertRaisesRegex(RuntimeError, "GROQ_API_KEY"):
            asyncio.run(SpeechService("", "model").transcribe_voice("sample.mp3", b"audio"))
