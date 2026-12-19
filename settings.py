"""Application settings loaded from environment variables."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Telegram
    telegram_bot_token: str = Field(..., alias="TELEGRAM_BOT_TOKEN")

    # Groq
    groq_api_key: str = Field(..., alias="GROQ_API_KEY")

    # Optional TTS
    tts_api_key: str = Field(default="", alias="TTS_API_KEY")
    tts_provider: str = Field(default="none", alias="TTS_PROVIDER")

    # Database
    database_path: str = Field(default="./data/qatar_arabic.db", alias="DATABASE_PATH")

    # Admins
    admin_user_ids: str = Field(default="", alias="ADMIN_USER_IDS")

    # Rate limits
    ai_daily_limit_free: int = Field(default=30, alias="AI_DAILY_LIMIT_FREE")
    ai_daily_limit_premium: int = Field(default=150, alias="AI_DAILY_LIMIT_PREMIUM")

    # App
    app_env: str = Field(default="production", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    webhook_url: str = Field(default="", alias="WEBHOOK_URL")
    port: int = Field(default=8080, alias="PORT")
    secret_token: str = Field(default="change_me", alias="SECRET_TOKEN")
    backup_dir: str = Field(default="./backups", alias="BACKUP_DIR")

    @field_validator("admin_user_ids", mode="before")
    @classmethod
    def parse_admins(cls, v: str | int | list) -> str:
        if isinstance(v, list):
            return ",".join(str(x) for x in v)
        return str(v) if v is not None else ""

    def get_admin_ids(self) -> List[int]:
        if not self.admin_user_ids.strip():
            return []
        return [int(x.strip()) for x in self.admin_user_ids.split(",") if x.strip()]

    @property
    def db_path(self) -> Path:
        p = Path(self.database_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def is_webhook(self) -> bool:
        return bool(self.webhook_url.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()


# Convenience for modules that import settings at load time
def load_settings() -> Settings:
    return get_settings()
