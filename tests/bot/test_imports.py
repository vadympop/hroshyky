import json

import pytest
from aiogram import Dispatcher

from hroshyky.bot.utils import import_report
from hroshyky.bot.utils.consts import MESSAGE_LENGTH
from hroshyky.bot.utils.texts import EN, UK
from hroshyky.domains.imports.consts import MAX_FILE_SIZE
from hroshyky.domains.imports.exceptions import UnreadableFileError
from hroshyky.domains.imports.workbook import Review, ReviewReason
from hroshyky.domains.services import Services
from tests.bot.chat import Chat, add_wallet, plain
from tests.conftest import register
from tests.spreadsheet import PURCHASES, Cell, day, spreadsheet

UNREADABLE = EN.errors[UnreadableFileError]


@pytest.fixture
async def chat(chat: Chat) -> Chat:
    await add_wallet(chat, "Tatra", "100")
    await add_wallet(chat, "Mono", "1000", currency="UAH")
    return chat


async def balances(chat: Chat) -> list[str]:
    await chat.send("/wallets")
    return [plain(label) for label in chat.labels if ":" in label]


async def import_file(chat: Chat) -> list[str]:
    await chat.send_file("Expenses.xlsx", spreadsheet())
    await chat.tap("💳 Tatra")
    await chat.tap("💳 Mono")
    return await chat.tap(EN.run_import)


async def test_import(chat: Chat) -> None:
    before = await balances(chat)
    assert await chat.send("/import") == [EN.ask_import_file]

    summary, question = await chat.send_file("Expenses.XLSX", spreadsheet())
    assert plain(summary).splitlines() == [
        "The file has new records. Purchases: 3, with 4 items. Other expenses: 5.",
        "",
        "03.2025: 25,95 €",
        "Total: 25,95 €",
    ]
    assert plain(question) == (
        "Which wallet paid for the expenses that name no wallet? "
        "There are 7 of them, 15,95 € in total."
    )
    assert chat.labels == ["💳 Tatra", "💳 Mono", EN.cancel]
    [question] = await chat.tap("💳 Tatra")
    assert plain(question) == "Which wallet does the file call «моно»? Expenses: 1, 10,00 €."
    [check] = await chat.tap("💳 Mono")
    assert "Not named → 💳 Tatra\nмоно → 💳 Mono" in check
    [answer] = await chat.tap(EN.run_import)

    assert answer == EN.imported.format(count=8)
    assert await balances(chat) == before
    await chat.send("/history")
    assert plain(chat.labels[0]) == "07.03.2025  -450,00 ₴  Обід (450грн мон…"


async def test_the_same_file_again_and_undo(chat: Chat) -> None:
    await import_file(chat)

    assert await chat.send_file("Expenses.xlsx", spreadsheet()) == [EN.nothing_to_import]
    assert await chat.tap(EN.undo_import) == [EN.ask_undo_import]
    assert await chat.tap(EN.cancel) == [EN.cancelled]
    await chat.send("/import")
    await chat.tap(EN.undo_import)
    assert await chat.tap(EN.delete) == [EN.import_undone.format(count=8)]
    assert await chat.send("/history") == [EN.no_history]


async def test_only_new_rows_are_offered(chat: Chat) -> None:
    await import_file(chat)
    more: list[list[Cell]] = [
        *PURCHASES,
        [day(6), "Чай", "Продукти", 1.0, 2.0, 2.0, None, "Кауф"],
    ]

    summary, _ = await chat.send_file("Expenses.xlsx", spreadsheet(more))

    assert "Purchases: 1, with 1 items. Other expenses: 0." in summary
    assert EN.import_left_out.format(count=8) in summary
    # Nothing new names a wallet, so there is one question.
    [check] = await chat.tap("💳 Tatra")
    assert check.startswith("Wallets in the file:\nNot named → 💳 Tatra\n\n")
    assert await chat.tap(EN.run_import) == [EN.imported.format(count=1)]


async def test_what_was_not_read_is_listed(chat: Chat) -> None:
    file = spreadsheet(cells={"I3": "робота", "I4": "робота"})

    _, review, _ = await chat.send_file("Expenses.xlsx", file)

    assert review == f"{EN.review_titles[ReviewReason.NOT_READ]}\n• Березень, I3, I4: робота"


def test_long_list_takes_several_messages() -> None:
    reviews = [
        Review(ReviewReason.NOT_READ, "Березень", (f"A{number}",), "long " * 100)
        for number in range(50)
    ]

    messages = import_report.review(reviews, EN)

    assert len(messages) == 4
    assert all(len(message) <= MESSAGE_LENGTH for message in messages)
    text = "\n".join(messages)
    assert all(f"A{number}:" in text for number in range(50))


async def test_double_tap_answers_one_question(chat: Chat) -> None:
    await chat.send_file("Expenses.xlsx", spreadsheet())
    tatra = next(b.callback_data for b in chat.buttons if b.text == "💳 Tatra") or ""

    await chat.tap_data(tatra)
    assert await chat.tap_data(tatra) == []

    [check] = await chat.tap("💳 Mono")
    assert "Not named → 💳 Tatra\nмоно → 💳 Mono" in check


async def test_old_buttons_do_not_import(chat: Chat) -> None:
    await chat.send_file("Expenses.xlsx", spreadsheet())
    await chat.tap("💳 Tatra")
    await chat.tap("💳 Mono")
    run = next(b.callback_data for b in chat.buttons if b.text == EN.run_import) or ""
    await chat.tap(EN.cancel)

    assert await chat.tap_data(run) == [EN.outdated_button]
    assert await chat.send("/history") == [EN.no_history]


async def test_files_that_cannot_be_read(chat: Chat) -> None:
    assert await chat.send_file("Expenses.xlsx", b"text") == [UNREADABLE]
    size = MAX_FILE_SIZE + 1
    assert await chat.send_file("Expenses.xlsx", spreadsheet(), size) == [UNREADABLE]
    assert await chat.send_file("Expenses.csv", b"text") == [EN.not_understood]


async def test_a_wallet_comes_first(dispatcher: Dispatcher, services: Services) -> None:
    await register(services, 8)
    chat = Chat(dispatcher, telegram_id=8)

    assert await chat.send_file("Expenses.xlsx", spreadsheet()) == [EN.no_wallets]


async def test_dialog_can_be_stored(chat: Chat, dispatcher: Dispatcher) -> None:
    await chat.send_file("Expenses.xlsx", spreadsheet())
    await chat.tap("💳 Tatra")

    storage = dispatcher.storage
    [record] = storage.storage.values()  # type: ignore[attr-defined]
    assert json.loads(json.dumps(record.data)) == record.data


async def test_ukrainian(chat: Chat) -> None:
    await chat.send(EN.menu_language)
    await chat.tap("Українська")

    summary, question = await chat.send_file("Витрати.xlsx", spreadsheet())

    assert summary.startswith("У файлі є нові записи. Покупок: 3, товарів у них: 4.")
    assert "Їх 7, разом" in question
    assert chat.labels[-1] == UK.cancel
