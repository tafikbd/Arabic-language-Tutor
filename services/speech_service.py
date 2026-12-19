import asyncio
import shutil
import tempfile
from pathlib import Path

from services.groq_service import GroqSpeechToText


class SpeechService:
    def __init__(self, api_key: str, model: str):
        self.transcriber = GroqSpeechToText(api_key, model)

    async def transcribe_voice(self, filename: str, data: bytes) -> tuple[str, float | None]:
        if not data or len(data) > 20 * 1024 * 1024:
            raise ValueError("ভয়েস ফাইল খালি বা ২০ MB-এর বেশি।")
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg or not filename.lower().endswith((".ogg", ".oga", ".opus")):
            return await self.transcriber.transcribe(filename, data)
        with tempfile.TemporaryDirectory(prefix="arabic-tutor-") as directory:
            source = Path(directory) / "telegram.ogg"
            target = Path(directory) / "audio.wav"
            source.write_bytes(data)
            process = await asyncio.create_subprocess_exec(
                ffmpeg, "-nostdin", "-v", "error", "-y", "-i", str(source),
                "-ar", "16000", "-ac", "1", str(target),
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            _, stderr = await asyncio.wait_for(process.communicate(), timeout=20)
            if process.returncode:
                raise RuntimeError(f"FFmpeg audio conversion failed: {stderr.decode(errors='replace')[:400]}")
            return await self.transcriber.transcribe(target.name, target.read_bytes())
