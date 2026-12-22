"""Builds a small spreadsheet in the layout of the old expense file, with invented expenses."""

import datetime
import io
from collections.abc import Mapping

from openpyxl import Workbook

type Cell = str | float | datetime.datetime | None


def day(day: int, month: int = 3, year: int = 2025) -> datetime.datetime:
    return datetime.datetime(year, month, day)


# The columns are: date, name, category, quantity, price, total, price in hryvnias, shop.
PURCHASES: list[list[Cell]] = [
    [day(3), "Молоко", "Продукти", 2.0, 0.75, 1.5, None, "Кауф"],
    [day(3), "Сир", "Йогурти", 0.215, 9.99, 2.14785, None, "Кауф"],
    [day(3), "Мило", "Дрогерія", 1.0, 1.2, 1.2, None, "Дм"],
    [day(5), "Хліб", "Кайзерки", 1.0, 1.1, 1.1, None, "Кауф"],
]
# The columns are: date, name, amount and two notes.
OTHER: list[list[Cell]] = [
    ["Стірки", 2.0, 3.0, 6.0, None],
    ["Інше", 14.0, None, None, None],
    ["Сума", 26.0, None, "Середній курс €", 45.0],
    [None, None, None, None, None],
    ["Інші витрати", None, None, None, None],
    ["Дата", "Назва", "Сума", None, None],
    [None, "Квиток", 2.0, None, None],
    [day(7), "Батончик", 1.0, None, None],
    [None, "Батончик", 1.0, None, None],
    [None, "Обід", 10.0, "450грн моно", None],
]


def spreadsheet(
    purchases: list[list[Cell]] = PURCHASES,
    other: list[list[Cell]] = OTHER,
    title: str = "Витрати 2025 Березень",
    cells: Mapping[str, Cell] | None = None,
) -> bytes:
    """One sheet. `cells` go in last, over everything else."""
    workbook = Workbook()
    sheet = workbook.active
    assert sheet
    sheet.title = "Березень"
    sheet["A1"] = title
    headings = ["Дата", "Назва", "Категорія", "К-ть", "Ціна, €", "Сума, €", "Ціна, ₴", "Магазин"]
    for column, heading in enumerate([*headings, None, "Березень"], 1):
        sheet.cell(2, column, heading)
    for first_column, rows in ((1, purchases), (10, other)):
        for number, row in enumerate(rows, 3):
            for column, value in enumerate(row, first_column):
                sheet.cell(number, column, value)
    for address, value in (cells or {}).items():
        sheet[address] = value
    file = io.BytesIO()
    workbook.save(file)
    return file.getvalue()
