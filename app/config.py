import os
from dataclasses import dataclass

from dotenv import load_dotenv


class ConfigError(ValueError):
    pass


@dataclass(frozen=True, repr=False)
class Settings:
    token: str
    allowed_id: int
    database_path: str

    @classmethod
    def load(cls):
        load_dotenv()
        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        if not token:
            raise ConfigError("Задайте TELEGRAM_BOT_TOKEN.")
        raw_id = os.getenv("TELEGRAM_ALLOWED_USER_ID", "").strip()
        if not raw_id.isascii() or not raw_id.isdecimal() or len(raw_id) > 18 or int(raw_id) <= 0:
            raise ConfigError("Задайте числовой TELEGRAM_ALLOWED_USER_ID.")
        database = os.getenv("AUCTION_DB_PATH", "auctions.sqlite3").strip()
        if not database or database == ":memory:":
            raise ConfigError("Задайте AUCTION_DB_PATH как путь к файлу SQLite.")
        for flag in ("LLM_ENABLED", "MARKET_API_ENABLED"):
            value = os.getenv(flag, "false").strip().lower()
            if value not in {"true", "false"}:
                raise ConfigError(f"{flag} должен быть true или false.")
            if value == "true":
                raise ConfigError(f"{flag}: интеграция запланирована. Оставьте false.")
        return cls(token, int(raw_id), database)
