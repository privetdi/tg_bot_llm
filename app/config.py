import os
from dataclasses import dataclass

from dotenv import load_dotenv


class ConfigError(ValueError):
    pass


@dataclass(frozen=True, repr=False)
class Settings:
    token: str
    allowed_id: int
    llm_enabled: bool
    provider: str
    model: str
    api_key: str
    base_url: str

    @classmethod
    def load(cls):
        load_dotenv()
        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        if not token:
            raise ConfigError("Задайте TELEGRAM_BOT_TOKEN.")
        raw_id = os.getenv("TELEGRAM_ALLOWED_USER_ID", "").strip()
        if not raw_id.isascii() or not raw_id.isdecimal() or int(raw_id) <= 0:
            raise ConfigError("Задайте числовой TELEGRAM_ALLOWED_USER_ID.")
        enabled = os.getenv("LLM_ENABLED", "false").strip().lower()
        if enabled not in {"true", "false"}:
            raise ConfigError("LLM_ENABLED должен быть true или false.")
        provider = os.getenv("LLM_PROVIDER", "").strip()
        model = os.getenv("LLM_MODEL", "").strip()
        api_key = os.getenv("LLM_API_KEY", "").strip()
        base_url = os.getenv("LLM_BASE_URL", "").strip()
        if enabled == "true":
            if provider not in {"openai", "openai-compatible"}:
                raise ConfigError("LLM_PROVIDER должен быть openai или openai-compatible.")
            if not model:
                raise ConfigError("Задайте LLM_MODEL.")
            if provider == "openai" and not api_key:
                raise ConfigError("Задайте LLM_API_KEY.")
            if provider == "openai-compatible" and not base_url:
                raise ConfigError("Задайте LLM_BASE_URL.")
        return cls(token, int(raw_id), enabled == "true", provider, model, api_key, base_url)
