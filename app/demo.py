from pathlib import Path
from tempfile import TemporaryDirectory

from .auction import AuctionStore, fmt


def prepare_demo(store):
    auction = store.create("2026-12-17")
    a = store.add_need(auction, "А", "2026-12-23", 100, 60000, 1200, 300, 500)
    b = store.add_need(auction, "Б", "2026-12-24", 40, 60000, 1600, 300, 500)
    store.add_bid(auction, a, "Альфа", "2026-12-23", 60, 61800)
    alpha = store.add_bid(auction, a, "Альфа", "2026-12-23", 60, 61500)
    beta_a = store.add_bid(auction, a, "Бета", "2026-12-23", 40, 61900)
    store.add_bid(auction, b, "Гамма", "2026-12-25", 40, 62100)
    beta_b = store.add_bid(auction, b, "Бета", "2026-12-24", 40, 62350)
    return auction, {alpha: 60, beta_a: 40, beta_b: 40}


def main():
    with TemporaryDirectory() as temp:
        path = Path(temp) / "demo.sqlite3"
        store = AuctionStore(path)
        auction, allocation = prepare_demo(store)
        store.close(auction, allocation)
        result = AuctionStore(path).result(auction)
        print(f'Закуплено {fmt(result["volume"])} т на {fmt(result["amount"])} ₽.')
        print(f'Учебных уведомлений: {len(result["notices"])}.')


if __name__ == "__main__":
    main()
