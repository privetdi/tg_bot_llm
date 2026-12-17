import logging
import sqlite3

from aiogram import Dispatcher
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message

from .auction import AuctionError, AuctionStore, fmt
from .demo import prepare_demo

log = logging.getLogger(__name__)

HELP = """Закупочные торги на тестовых данных.
/demo — создать пример с тремя поставщиками.
/new 2026-12-17 — создать торги.
/need 1 | А | 2026-12-23 | 100 | 60000 | 1200 | 300 | 500
Поля: ID торгов, площадка, дата, объём, базовая цена, доставка, упаковка, отсрочка.
/invitation 1 — показать запрос и ориентиры.
/bid 1 | 1 | Альфа | 2026-12-23 | 60 | 61500
Поля: ID торгов, ID строки, поставщик, дата, объём, цена.
/review 1 — история ставок для менеджера.
/prices 1 — обезличенные текущие цены.
/close 1 | 2:60,3:40,5:40 | подтвердить
Для отличающихся дат добавьте четвёртое поле: принять даты.
/result 1 — подробный итог и учебные уведомления.
/public 1 — обезличенный итог."""


def fields(args, count):
    parts = [piece.strip() for piece in args.split("|")]
    if len(parts) != count or any(not part for part in parts):
        raise AuctionError("Неверное число полей. Пример команды есть в /start.")
    return parts


def identifier(value):
    if not value.isascii() or not value.isdecimal() or len(value) > 18 or int(value) == 0:
        raise AuctionError("Укажите положительный числовой ID.")
    return int(value)


def show_result(result):
    lines = [f'Закуплено {fmt(result["volume"])} т на {fmt(result["amount"])} ₽.']
    for need, volume in result["unfilled"].items():
        if volume:
            lines.append(f'Строка №{need}: осталось {fmt(volume)} т.')
    for supplier, notices in result["notices"].items():
        lines.append(f"Учебное уведомление для {supplier}:")
        lines.extend(notices)
    return "\n".join(lines)


def handle_command(store, command, args):
    if command == "/start":
        return HELP
    if command == "/demo":
        auction, allocation = prepare_demo(store)
        selected = ",".join(f"{bid}:{volume}" for bid, volume in allocation.items())
        return (f"Созданы тестовые торги №{auction}. /invitation {auction}, /review {auction}, /prices {auction}\n"
                f"Команда завершения после проверки: /close {auction} | {selected} | подтвердить")
    if command == "/new":
        return f"Созданы тестовые торги №{store.create(args)}. Добавьте строки через /need."
    if command == "/need":
        auction, *need = fields(args, 8)
        return f"Сохранена строка №{store.add_need(identifier(auction), *need)}."
    if command == "/bid":
        auction, need, *bid = fields(args, 6)
        return f"Сохранена ставка №{store.add_bid(identifier(auction), identifier(need), *bid)}."
    if command == "/close":
        parts = fields(args, 4 if args.count("|") == 3 else 3)
        auction, raw, confirm, *dates = parts
        if confirm != "подтвердить" or (dates and dates != ["принять даты"]):
            raise AuctionError("Для закрытия укажите «подтвердить».")
        selected = {}
        for pair in raw.split(","):
            bid, separator, volume = pair.partition(":")
            if not separator:
                raise AuctionError("Укажите ставки в формате ID:объём.")
            bid_id = identifier(bid.strip())
            if bid_id in selected:
                raise AuctionError("Ставка указана дважды.")
            selected[bid_id] = volume.strip()
        return show_result(store.close(identifier(auction), selected, accept_other_dates=bool(dates)))
    if command == "/invitation":
        data = store.invitation(identifier(args))
        lines = [f'Тестовые торги №{data["id"]} от {data["day"]}. Всего {fmt(data["volume"])} т.']
        for row in data["needs"]:
            lines.append(f'№{row["id"]} · {row["site"]} · {row["due"]} · {fmt(row["volume"])} т. '
                         f'Ориентир {fmt(row["reference"])} ₽/т '
                         f'({fmt(row["base"])} + {fmt(row["delivery"])} + '
                         f'{fmt(row["packing"])} + {fmt(row["credit"])}).')
        return "\n".join(lines)
    if command == "/review":
        view = store.manager_view(identifier(args))
        lines = []
        for bid in view["bids"]:
            status = "актуальная" if bid["current"] else "заменена"
            mismatch = f', запрошено на {bid["requested_due"]}' if bid["date_differs"] else ""
            lines.append(f'№{bid["id"]} {bid["supplier"]}, {bid["site"]}: {fmt(bid["volume"])} т, '
                         f'{fmt(bid["price"])} ₽/т, {bid["due"]} ({status}{mismatch}). '
                         f'Остаток при выборе только этой ставки: {fmt(bid["shortfall"])} т.')
        if view["no_bid"]:
            lines.append("Нет предложений: " + ", ".join(view["no_bid"]))
        return "\n".join(lines) or "Ставок пока нет."
    if command in {"/prices", "/public"}:
        auction = identifier(args)
        prices = store.public_prices(auction) if command == "/prices" else store.result(auction)["public_prices"]
        label = "Текущие цены" if command == "/prices" else "Торги закрыты. Итоговые цены"
        return f"{label}: " + (", ".join(f"{fmt(p)} ₽/т" for p in prices) or "нет предложений")
    if command == "/result":
        return show_result(store.result(identifier(args)))
    raise AuctionError("Неизвестная команда. Список доступен в /start.")


def build_dispatcher(allowed_id: int, store: AuctionStore):
    dispatcher = Dispatcher()

    @dispatcher.message()
    async def handle(message: Message):
        if not message.from_user or message.from_user.id != allowed_id or message.chat.type != "private":
            result = "Доступ запрещён"
        elif not message.text:
            result = "Данные невалидны"
        else:
            command, _, args = message.text.strip().partition(" ")
            try:
                result = handle_command(store, command.split("@", 1)[0], args.strip())
            except AuctionError as exc:
                result = str(exc)
            except sqlite3.Error as exc:
                log.warning("Сбой хранилища: %s", type(exc).__name__)
                result = "Не удалось выполнить операцию. Попробуйте ещё раз."
        try:
            for start in range(0, len(result), 1800):
                await message.answer(result[start:start + 1800])
        except (TelegramAPIError, OSError) as exc:
            log.warning("Не удалось отправить ответ: %s", type(exc).__name__)

    return dispatcher
