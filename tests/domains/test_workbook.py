import datetime
import io
import zipfile
from decimal import Decimal

import pytest

from hroshyky.domains.categories.enums import DefaultCategory
from hroshyky.domains.imports import workbook as module
from hroshyky.domains.imports.exceptions import UnreadableFileError
from hroshyky.domains.imports.workbook import Month, Review, ReviewReason, read_workbook
from tests.spreadsheet import OTHER, PURCHASES, Cell, day, spreadsheet

D = Decimal

SHEET = "Березень"


def read(file: bytes | None = None) -> Month:
    [month] = read_workbook(file or spreadsheet()).months
    return month


def reviews(file: bytes) -> list[tuple[ReviewReason, str, str]]:
    found = read_workbook(file).review
    return [(review.reason, ",".join(review.cells), review.text) for review in found]


def test_items_of_one_shop_and_day_make_a_purchase() -> None:
    month = read()

    assert [(p.date.day, p.shop, p.amount) for p in month.purchases] == [
        (3, "Kaufland", D("3.65")),
        (3, "dm", D("1.20")),
        (5, "Kaufland", D("1.10")),
    ]
    milk, cheese = month.purchases[0].items
    assert (milk.name, milk.quantity, milk.total) == ("Молоко", D(2), D("1.50"))
    assert milk.category is DefaultCategory.GROCERIES
    # Rounded to cents, as on a receipt.
    assert (cheese.quantity, cheese.total) == (D("0.215"), D("2.15"))


def test_other_expenses() -> None:
    month = read()

    assert [(e.date.day, e.note, e.wallet, e.amount) for e in month.expenses] == [
        (1, "Стірки × 2", None, D(6)),
        # Without a date it is the start of the month, or the day above.
        (1, "Квиток", None, D(2)),
        (7, "Батончик", None, D(1)),
        (7, "Батончик", None, D(1)),
        (7, "Обід (450грн моно)", "моно", D(10)),
    ]
    assert month.expenses[-1].hryvnias == D(450)
    assert month.expenses[1].category is DefaultCategory.TRANSPORT
    assert (month.first_day, month.rate) == (datetime.date(2025, 3, 1), D(45))
    assert month.total == D("25.95")


def test_nothing_to_review_in_a_clean_file() -> None:
    assert reviews(spreadsheet()) == []


def test_every_row_has_its_own_key_that_stays_the_same() -> None:
    keys = [record.key for record in read().records]

    assert len(set(keys)) == len(keys)
    assert [record.key for record in read().records] == keys


def test_a_date_filled_in_later_keeps_the_key() -> None:
    dated = [*OTHER[:6], [day(9), "Квиток", 2.0, None, None], *OTHER[7:]]

    before, after = read().expenses[1], read(spreadsheet(other=dated)).expenses[1]

    assert before.date != after.date
    assert before.key == after.key


def test_unclear_cells_are_reported() -> None:
    purchases: list[list[Cell]] = [
        *PURCHASES,
        [day(6), "Олія", "Продукти", 1.0, 3.0, ".", None, "Кауф"],
    ]

    found = reviews(
        spreadsheet(purchases, cells={"I3": "робота", "I4": "робота", "K6": "мінус 5 євро"})
    )

    assert found == [
        (ReviewReason.NOT_READ, "I3,I4", "робота"),
        (ReviewReason.NOT_READ, "A7", "06.03.2025 · Олія · Продукти · 1 · 3 · . · Кауф"),
        (ReviewReason.NOT_READ, "J6", "мінус 5 євро"),
    ]


def test_an_unknown_table_is_reported_and_not_imported() -> None:
    other: list[list[Cell]] = [*OTHER, ["З іншого рахунку:"], ["20євро", "інтернет"]]

    assert read(spreadsheet(other=other)).total == read().total
    assert [text for _, _, text in reviews(spreadsheet(other=other))] == [
        "З іншого рахунку:",
        "20євро · інтернет",
    ]


def test_income_is_only_counted() -> None:
    other: list[list[Cell]] = [
        *OTHER,
        ["Надходження:", "€"],
        ["1000грн", 22.22],
        [None, 50.0, "подарунок"],
        ["Разом:", 72.22],
    ]

    book = read_workbook(spreadsheet(other=other))

    assert book.income_rows == 2
    assert book.months[0].total == read().total
    assert book.review == ()


@pytest.mark.parametrize("wallet", ["Пумб", "єврову"])
def test_a_purchase_paid_from_another_wallet_is_counted_once(wallet: str) -> None:
    purchases: list[list[Cell]] = [
        *PURCHASES,
        [f"Оплачено через {wallet}:"],
        [day(8), "Рис", "Продукти", 1.0, 2.0, 2.0, None, "Лідл"],
        [day(8), "Чай", "Продукти", 1.0, 3.0, 3.0, None, "Лідл"],
    ]
    note = "Еврова" if wallet == "єврову" else wallet
    other: list[list[Cell]] = [
        *OTHER,
        [None, "З іншої карти"],
        ["Дата", "Назва", "Сума", 9.0],
        # Nearly the same total too, but the next one is closer.
        [day(8), "Кава", 4.8, note],
        [day(8), "Закуп", 5.1, note],
        [day(9), "Закуп", 5.0, note],
    ]

    month = read(spreadsheet(purchases=purchases, other=other))

    assert (month.purchases[-1].shop, month.purchases[-1].wallet) == (
        "Lidl",
        month.expenses[-1].wallet,
    )
    assert [e.amount for e in month.expenses[-2:]] == [D("4.80"), D(5)]
    assert reviews(spreadsheet(purchases=purchases, other=other)) == [
        (ReviewReason.REPEATED, "J16", "Закуп: 5.10 €")
    ]


def test_swapped_day_and_month() -> None:
    # 4 March, written the American way.
    other: list[list[Cell]] = [*OTHER, [day(3, month=4), "Чай", 1.0]]

    assert read(spreadsheet(other=other)).expenses[-1].date == datetime.date(2025, 3, 4)
    assert reviews(spreadsheet(other=other)) == [
        (ReviewReason.DATE_SWAPPED, "J13", "Чай: 03.04.2025 → 04.03.2025")
    ]


def test_a_date_in_another_month_stays() -> None:
    purchases: list[list[Cell]] = [[day(31, month=1), "Чай", "Продукти", 1.0, 1.0, 1.0, None, "Дм"]]

    assert read(spreadsheet(purchases=purchases)).purchases[0].date == datetime.date(2025, 1, 31)


def test_a_date_far_from_its_month_is_a_mistake() -> None:
    other: list[list[Cell]] = [*OTHER, [day(20, year=2055), "Чай", 1.0]]

    assert reviews(spreadsheet(other=other)) == [
        (ReviewReason.NOT_READ, "J13", "20.03.2055 · Чай · 1")
    ]


def test_other_layouts_are_refused() -> None:
    with pytest.raises(UnreadableFileError):
        read_workbook(spreadsheet(title="Budget"))


def test_broken_files_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    empty_archive = io.BytesIO()
    zipfile.ZipFile(empty_archive, "w").close()

    for content in (b"", b"not a spreadsheet", empty_archive.getvalue()):
        with pytest.raises(UnreadableFileError):
            read_workbook(content)
    monkeypatch.setattr(module, "_MAX_UNPACKED_SIZE", 100)
    with pytest.raises(UnreadableFileError):
        read_workbook(spreadsheet())


def test_review_names_the_sheet() -> None:
    [review] = read_workbook(spreadsheet(cells={"I3": "робота"})).review

    assert review == Review(ReviewReason.NOT_READ, SHEET, ("I3",), "робота")
