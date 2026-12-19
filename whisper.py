"""Speech transcription via Groq Whisper."""
from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from typing import Optional

from groq import AsyncGroq

from config.settings import get_settings

logger = logging.getLogger(__name__)


class WhisperService:
    def __init__(self):
        settings = get_settings()
        self.client = AsyncGroq(api_key=settings.groq_api_key)
        self.model = "whisper-large-v3"

    async def transcribe(
        self,
        audio_path: str | Path,
        language: str = "ar",
        prompt: Optional[str] = None,
    ) -> str:
        """Transcribe audio file. Returns text (Arabic expected)."""
        path = Path(audio_path)
        if not path.exists():
            raise FileNotFoundError(f"Audio not found: {path}")

        try:
            with open(path, "rb") as f:
                transcription = await self.client.audio.transcriptions.create(
                    file=(path.name, f.read()),
                    model=self.model,
                    language=language,
                    prompt=prompt or "Arabic speech for language learning.",
                    response_format="text",
                )
            # API may return str or object
            if isinstance(transcription, str):
                return transcription.strip()
            return str(getattr(transcription, "text", transcription)).strip()
        except Exception as e:
            logger.exception("Whisper transcription failed")
            raise RuntimeError(f"Transcription failed: {e}") from e

    async def transcribe_bytes(
        self,
        data: bytes,
        filename: str = "voice.ogg",
        language: str = "ar",
    ) -> str:
        with tempfile.NamedTemporaryFile(suffix=Path(filename).suffix or ".ogg", delete=False) as tmp:
            tmp.write(data)
            tmp_path = tmp.name
        try:
            return await self.transcribe(tmp_path, language=language)
        finally:
            Path(tmp_path).unlink(missing_ok=True)


_whisper: Optional[WhisperService] = None


def get_whisper() -> WhisperService:
    global _whisper
    if _whisper is None:
        _whisper = WhisperService()
    return _whisper
