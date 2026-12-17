from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class OfferDraft:
    price_per_tonne: Decimal | None
    volume_tonnes: Decimal | None
    delivery_date: date | None


class OfferExtractor(Protocol):
    async def extract(self, text: str) -> OfferDraft:
        """Подготовить черновик. Запись ставки требует подтверждения."""
        ...


@dataclass(frozen=True)
class MarketQuote:
    observed_on: date
    source: str
    price_per_tonne: Decimal


class MarketPriceSource(Protocol):
    async def quote_for(self, trade_day: date) -> MarketQuote | None:
        """Вернуть цену на дату торгов или None при отсутствии значения."""
        ...
