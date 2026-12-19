import asyncio
import os
import tempfile
from pathlib import Path


class TextToSpeech:
    def __init__(self, provider: str = "none"):
        self.provider = provider

    async def synthesize(self, text: str) -> Path | None:
        if self.provider == "none":
            return None
        if self.provider != "gtts":
            raise ValueError("TTS_PROVIDER must be 'none' or 'gtts'.")
        try:
            from gtts import gTTS
        except ImportError as exc:
            raise RuntimeError("Install gTTS to enable TTS_PROVIDER=gtts.") from exc
        descriptor, name = tempfile.mkstemp(prefix="arabic-tutor-", suffix=".mp3")
        os.close(descriptor)
        path = Path(name)
        try:
            await asyncio.to_thread(gTTS(text=text, lang="ar").save, str(path))
            return path
        except Exception:
            path.unlink(missing_ok=True)
            raise
