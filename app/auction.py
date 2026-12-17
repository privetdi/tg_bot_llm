import sqlite3
from contextlib import contextmanager
from datetime import date
from decimal import Decimal, InvalidOperation

SUPPLIERS = ("Альфа", "Бета", "Гамма")


class AuctionError(ValueError):
    pass


def number(value, label, *, allow_zero=False):
    try:
        result = Decimal(str(value).replace(",", "."))
    except InvalidOperation:
        raise AuctionError(f"{label}: укажите число.") from None
    if not result.is_finite() or result < 0 or (result == 0 and not allow_zero):
        raise AuctionError(f"{label}: {'укажите неотрицательное' if allow_zero else 'укажите положительное'} число.")
    if result > 1_000_000_000 or result.as_tuple().exponent < -3:
        raise AuctionError(f"{label}: максимум 1 000 000 000 и три знака после запятой.")
    return result


def day(value):
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise AuctionError("Укажите дату в формате ГГГГ-ММ-ДД.") from None


def fmt(value):
    text = format(Decimal(value), ",f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text.replace(",", " ").replace(".", ",")


class AuctionStore:
    def __init__(self, path):
        self.path = path
        with self.transaction(write=True) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS auctions (
                    id INTEGER PRIMARY KEY, day TEXT NOT NULL, closed INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS needs (
                    id INTEGER PRIMARY KEY, auction_id INTEGER NOT NULL REFERENCES auctions(id),
                    site TEXT NOT NULL, due TEXT NOT NULL, volume TEXT NOT NULL,
                    base TEXT NOT NULL, delivery TEXT NOT NULL, packing TEXT NOT NULL, credit TEXT NOT NULL,
                    UNIQUE(auction_id, site, due)
                );
                CREATE TABLE IF NOT EXISTS invited (
                    auction_id INTEGER NOT NULL REFERENCES auctions(id), supplier TEXT NOT NULL,
                    PRIMARY KEY(auction_id, supplier)
                );
                CREATE TABLE IF NOT EXISTS bids (
                    id INTEGER PRIMARY KEY, need_id INTEGER NOT NULL REFERENCES needs(id),
                    supplier TEXT NOT NULL, due TEXT NOT NULL, volume TEXT NOT NULL, price TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS awards (
                    bid_id INTEGER PRIMARY KEY REFERENCES bids(id), volume TEXT NOT NULL
                );
            """)

    @contextmanager
    def transaction(self, *, write=False):
        db = sqlite3.connect(self.path, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def create(self, trade_day):
        with self.transaction(write=True) as db:
            auction_id = db.execute("INSERT INTO auctions(day) VALUES (?)", (day(trade_day),)).lastrowid
            db.executemany("INSERT INTO invited VALUES (?, ?)", [(auction_id, s) for s in SUPPLIERS])
            return auction_id

    @staticmethod
    def _auction(db, auction_id, *, open_only=False):
        row = db.execute("SELECT * FROM auctions WHERE id=?", (auction_id,)).fetchone()
        if row is None:
            raise AuctionError("Торги не найдены.")
        if open_only and row["closed"]:
            raise AuctionError("Торги закрыты.")
        return row

    def add_need(self, auction_id, site, due, volume, base, delivery, packing, credit):
        site = site.strip()
        if not site or len(site) > 80:
            raise AuctionError("Укажите название площадки длиной до 80 символов.")
        volume = number(volume, "Объём")
        base = number(base, "Базовая цена")
        surcharges = [number(v, label, allow_zero=True) for v, label in
                      zip((delivery, packing, credit), ("Доставка", "Упаковка", "Отсрочка"))]
        due = day(due)
        with self.transaction(write=True) as db:
            auction = self._auction(db, auction_id, open_only=True)
            if due < auction["day"]:
                raise AuctionError("Дата поставки раньше даты торгов.")
            try:
                return db.execute(
                    "INSERT INTO needs(auction_id,site,due,volume,base,delivery,packing,credit) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    (auction_id, site, due, str(volume), str(base), *map(str, surcharges)),
                ).lastrowid
            except sqlite3.IntegrityError:
                raise AuctionError("Потребность для этой площадки и даты уже внесена.") from None

    def invitation(self, auction_id):
        with self.transaction() as db:
            auction = self._auction(db, auction_id)
            needs = db.execute("SELECT * FROM needs WHERE auction_id=? ORDER BY id", (auction_id,)).fetchall()
            lines = []
            for need in needs:
                line = dict(need)
                line["reference"] = sum(Decimal(need[key]) for key in ("base", "delivery", "packing", "credit"))
                lines.append(line)
            return {
                "id": auction_id, "day": auction["day"], "closed": bool(auction["closed"]),
                "needs": lines, "volume": sum((Decimal(row["volume"]) for row in needs), Decimal(0)),
            }

    def add_bid(self, auction_id, need_id, supplier, due, volume, price):
        due = day(due)
        volume = number(volume, "Объём")
        price = number(price, "Цена")
        with self.transaction(write=True) as db:
            auction = self._auction(db, auction_id, open_only=True)
            if due < auction["day"]:
                raise AuctionError("Дата поставки раньше даты торгов.")
            if not db.execute("SELECT 1 FROM invited WHERE auction_id=? AND supplier=?",
                              (auction_id, supplier)).fetchone():
                raise AuctionError("Поставщик не приглашён.")
            if not db.execute("SELECT 1 FROM needs WHERE auction_id=? AND id=?",
                              (auction_id, need_id)).fetchone():
                raise AuctionError("Строка запроса не найдена.")
            return db.execute(
                "INSERT INTO bids(need_id,supplier,due,volume,price) VALUES (?,?,?,?,?)",
                (need_id, supplier, due, str(volume), str(price)),
            ).lastrowid

    @staticmethod
    def _bids(db, auction_id):
        rows = db.execute("""
            SELECT b.*, n.site, n.due AS requested_due, n.volume AS requested_volume
            FROM bids b JOIN needs n ON n.id=b.need_id WHERE n.auction_id=? ORDER BY b.id
        """, (auction_id,)).fetchall()
        latest = {(row["need_id"], row["supplier"]): row["id"] for row in rows}
        return [
            dict(row, current=row["id"] == latest[row["need_id"], row["supplier"]],
                 shortfall=max(Decimal(0), Decimal(row["requested_volume"]) - Decimal(row["volume"])),
                 date_differs=row["due"] != row["requested_due"])
            for row in rows
        ]

    def manager_view(self, auction_id):
        with self.transaction() as db:
            self._auction(db, auction_id)
            bids = self._bids(db, auction_id)
            invited = db.execute("SELECT supplier FROM invited WHERE auction_id=? ORDER BY supplier",
                                 (auction_id,)).fetchall()
            active = {bid["supplier"] for bid in bids}
            return {"bids": bids, "no_bid": [row[0] for row in invited if row[0] not in active]}

    def public_prices(self, auction_id):
        with self.transaction() as db:
            self._auction(db, auction_id)
            return sorted(Decimal(row["price"]) for row in self._bids(db, auction_id) if row["current"])

    def close(self, auction_id, allocations, *, accept_other_dates=False):
        if not allocations:
            raise AuctionError("Укажите хотя бы одно распределение.")
        volumes = {bid_id: number(v, "Распределённый объём") for bid_id, v in allocations.items()}
        with self.transaction(write=True) as db:
            self._auction(db, auction_id, open_only=True)
            current = {row["id"]: row for row in self._bids(db, auction_id) if row["current"]}
            by_need = {}
            for bid_id, volume in volumes.items():
                bid = current.get(bid_id)
                if bid is None:
                    raise AuctionError(f"Ставка №{bid_id} не найдена или устарела.")
                if volume > Decimal(bid["volume"]):
                    raise AuctionError(f"Объём превышает предложение №{bid_id}.")
                if bid["date_differs"] and not accept_other_dates:
                    raise AuctionError("Подтвердите альтернативную дату поставки.")
                need_id = bid["need_id"]
                by_need[need_id] = by_need.get(need_id, Decimal(0)) + volume
                if by_need[need_id] > Decimal(bid["requested_volume"]):
                    raise AuctionError(f"Распределение превышает потребность №{need_id}.")
            db.executemany("INSERT INTO awards VALUES (?,?)",
                           [(bid_id, str(volume)) for bid_id, volume in volumes.items()])
            db.execute("UPDATE auctions SET closed=1 WHERE id=?", (auction_id,))
        return self.result(auction_id)

    def result(self, auction_id):
        with self.transaction() as db:
            auction = self._auction(db, auction_id)
            if not auction["closed"]:
                raise AuctionError("Торги ещё не закрыты.")
            rows = db.execute("""
                SELECT b.supplier, b.due, b.price, a.volume, n.id AS need_id, n.site
                FROM awards a JOIN bids b ON b.id=a.bid_id JOIN needs n ON n.id=b.need_id
                WHERE n.auction_id=? ORDER BY n.id, b.id
            """, (auction_id,)).fetchall()
            needs = db.execute("SELECT * FROM needs WHERE auction_id=? ORDER BY id", (auction_id,)).fetchall()
            notices = {}
            allocated = {}
            lines = []
            for row in rows:
                line = dict(row)
                volume = Decimal(row["volume"])
                line["amount"] = volume * Decimal(row["price"])
                lines.append(line)
                allocated[row["need_id"]] = allocated.get(row["need_id"], Decimal(0)) + volume
                notice = (f'{row["site"]}: {fmt(volume)} т по {fmt(row["price"])} ₽/т, '
                          f'поставка {row["due"]}')
                notices.setdefault(row["supplier"], []).append(notice)
            return {
                "lines": lines, "amount": sum((row["amount"] for row in lines), Decimal(0)),
                "volume": sum(allocated.values(), Decimal(0)),
                "unfilled": {row["id"]: Decimal(row["volume"]) - allocated.get(row["id"], Decimal(0))
                             for row in needs},
                "public_prices": sorted({Decimal(row["price"]) for row in lines}),
                "notices": notices,
            }
