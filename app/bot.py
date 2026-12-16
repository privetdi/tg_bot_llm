import asyncio
import logging
from collections.abc import Awaitable, Callable

from aiogram import Dispatcher
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import CommandStart
from aiogram.types import Message

log = logging.getLogger(__name__)
Summarizer = Callable[[str], Awaitable[str]]


async def answer_for(texts: list[str | None], summarize: Summarizer | None) -> str:
    cleaned = []
    for text in texts:
        if text is None:
            return "Данные невалидны"
        text = text.strip()
        if not 3 <= len(text) <= 300:
            return "Введите текст от 3 до 300 символов"
        cleaned.append(text)

    if summarize is None:
        return "Пересказ сейчас недоступен."
    try:
        result = await summarize("\n".join(cleaned))
        if result.strip():
            return result
        log.warning("LLM вернула пустой ответ.")
    except Exception as exc:
        log.warning("Ошибка пересказа: %s", type(exc).__name__)
    return "Не удалось получить пересказ. Попробуйте ещё раз."


def build_dispatcher(allowed_id: int, summarize: Summarizer | None, *, delay: float = 2):
    dispatcher = Dispatcher()
    pending: dict[int, list[Message]] = {}

    async def send(message: Message, text: str):
        try:
            await message.answer(text)
        except (TelegramAPIError, OSError) as exc:
            log.warning("Не удалось отправить ответ: %s", type(exc).__name__)

    async def allowed(message: Message) -> bool:
        if message.from_user and message.from_user.id == allowed_id:
            return True
        await send(message, "Доступ запрещён")
        return False

    @dispatcher.message(CommandStart())
    async def start(message: Message):
        if await allowed(message):
            await send(message, "Отправьте текст от 3 до 300 символов. Я верну краткий пересказ.")

    @dispatcher.message()
    async def handle(message: Message):
        if not await allowed(message):
            return
        chat = message.chat.id
        batch = pending.setdefault(chat, [])
        batch.append(message)
        await asyncio.sleep(delay)
        if pending.get(chat) is not batch or batch[-1] is not message:
            return
        del pending[chat]
        result = await answer_for([part.text for part in batch], summarize)
        await send(message, result)

    return dispatcher
