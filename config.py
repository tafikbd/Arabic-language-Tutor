import os
from dataclasses import dataclass
from pathlib import Path


def is_authorized(user_id: int | None, allowed_user_id: int | None) -> bool:
    return user_id is not None and allowed_user_id is not None and user_id == allowed_user_id


@dataclass(frozen=True)
class Settings:
    bot_token: str
    groq_api_key: str
    groq_model: str
    whisper_model: str
    allowed_user_id: int | None
    timezone: str
    database_path: Path
    tts_provider: str
    daily_word_target: int

    @classmethod
    def from_env(cls) -> "Settings":
        user_id = os.getenv("ALLOWED_USER_ID", "").strip()
        return cls(
            bot_token=os.getenv("BOT_TOKEN", "").strip(),
            groq_api_key=os.getenv("GROQ_API_KEY", "").strip(),
            groq_model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip(),
            whisper_model=os.getenv("WHISPER_MODEL", "whisper-large-v3-turbo").strip(),
            allowed_user_id=int(user_id) if user_id else None,
            timezone=os.getenv("TIMEZONE", "Asia/Dhaka").strip(),
            database_path=Path(os.getenv("DATABASE_PATH", "data/tutor.sqlite3")),
            tts_provider=os.getenv("TTS_PROVIDER", "none").strip().lower(),
            daily_word_target=max(1, min(50, int(os.getenv("DAILY_WORD_TARGET", "15")))),
        )


def load_dotenv(path: Path = Path(".env")) -> None:
    """Load simple KEY=VALUE entries without overriding environment variables."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#") or "=" not in entry:
            continue
        key, value = entry.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))
