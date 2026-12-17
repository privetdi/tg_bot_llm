import asyncio
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.utils.token import TokenValidationError

from .auction import AuctionStore
from .bot import build_dispatcher
from .config import ConfigError, Settings


async def main():
    settings = Settings.load()
    dispatcher = build_dispatcher(settings.allowed_id, AuctionStore(settings.database_path))
    async with Bot(settings.token) as bot:
        await dispatcher.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    # Библиотека при сетевых ошибках может включать подробности запроса.
    logging.getLogger("aiogram").disabled = True
    for name in ("aiogram.dispatcher", "aiogram.event", "httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.CRITICAL + 1)
    try:
        asyncio.run(main())
    except (ConfigError, TokenValidationError, TelegramAPIError) as exc:
        logging.error("%s", str(exc) if isinstance(exc, ConfigError) else
                      "Не удалось запустить бота. Проверьте токен и связь с Telegram.")
        raise SystemExit(1) from None
