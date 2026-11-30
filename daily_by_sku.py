import argparse
import csv
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path


REQUIRED_COLUMNS = {"order_id", "order_date", "sku", "quantity", "price", "status"}


def delivered_amount(row):
    quantity = int(row["quantity"])
    price = Decimal(row["price"])
    if quantity <= 0 or not price.is_finite() or price < 0:
        raise ValueError("количество должно быть положительным, цена — неотрицательной")
    return quantity * price


def read_orders(source):
    orders = {}
    with source.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError("отсутствуют колонки " + ", ".join(sorted(missing)))

        for row in reader:
            try:
                if None in row or any(row[column] is None for column in REQUIRED_COLUMNS):
                    raise ValueError("количество полей не совпадает с заголовком")
                order_id = row["order_id"].strip()
                sku = row["sku"].strip()
                order_date = row["order_date"].strip()
                if not order_id or not sku:
                    raise ValueError("пустой order_id или sku")
                if date.fromisoformat(order_date).isoformat() != order_date:
                    raise ValueError("ожидается дата в формате ГГГГ-ММ-ДД")

                status = row["status"].strip().lower()
                if status == "canceled":
                    status = "cancelled"
                if status not in {"delivered", "cancelled"}:
                    raise ValueError(f"неизвестный статус {status!r}")

                amount = delivered_amount(row) if status == "delivered" else Decimal(0)
                order = (sku, order_date, status, amount)
                previous = orders.setdefault(order_id, order)
                if previous != order:
                    raise ValueError(f"противоречивые записи для заказа {order_id!r}")
            except (ValueError, InvalidOperation) as error:
                raise ValueError(f"строка {reader.line_num}: {error}") from error
    return orders


def summarize(orders):
    counts = defaultdict(int)
    revenue = defaultdict(Decimal)
    for sku, order_date, _, amount in orders.values():
        day = (sku, order_date)
        counts[day] += 1
        revenue[day] += amount

    for sku, order_date in sorted(counts):
        day = (sku, order_date)
        yield sku, order_date, counts[day], format(revenue[day], "f")


def main():
    parser = argparse.ArgumentParser(description="Подсчитывает заказы и выручку по артикулам и дням.")
    parser.add_argument("source", type=Path, nargs="?", default=Path("sales.csv"))
    parser.add_argument("-o", "--output", type=Path, default=Path("daily_by_sku.csv"))
    args = parser.parse_args()

    try:
        if args.source.resolve() == args.output.resolve():
            raise ValueError("пути к исходному файлу и результату должны различаться")
        orders = read_orders(args.source)
        with args.output.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(("sku", "order_date", "orders", "revenue"))
            writer.writerows(summarize(orders))
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"Ошибка: {error}\n")

    print(f"Результат сохранён в {args.output}. Заказов: {len(orders)}.")


if __name__ == "__main__":
    main()
