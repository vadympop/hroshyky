import datetime

import pytest
from aiogram import Dispatcher

from hroshyky.bot.utils.texts import EN, UK
from hroshyky.domains.services import Services
from hroshyky.domains.transactions.service import today
from tests.bot.chat import Chat, add_wallet, plain
from tests.conftest import register

TODAY = f"📅 {today():%d.%m.%Y}"


@pytest.fixture
async def chat(chat: Chat) -> Chat:
    """Somebody with a card in euros, cash in euros and a card in hryvnias."""
    await add_wallet(chat, "Tatra", "100")
    await add_wallet(chat, "Pocket", "50", icon="💵")
    await add_wallet(chat, "Mono", "1000", currency="UAH")
    return chat


async def balances(chat: Chat) -> list[str]:
    await chat.send("/wallets")
    return [plain(label) for label in chat.labels if ":" in label]


async def details(chat: Chat, line: str) -> list[str]:
    """Send a line, and return what the bot saved, line by line."""
    [answer] = await chat.send(line)
    return plain(answer).splitlines()


async def test_expense_in_one_line(chat: Chat) -> None:
    answer = await details(chat, "12.5 obed cash")

    assert answer == [
        EN.saved,
        "",
        "➖ Expense: 12,50 €",
        EN.no_category,
        "💵 Pocket",
        TODAY,
        "📝 obed",
        "",
        EN.ask_category,
    ]
    [answer_] = await chat.tap("🍽 Eating out")
    assert "🍽 Eating out" in answer_
    assert await balances(chat) == [
        "💳 Tatra: 100,00 €",
        "💵 Pocket: 37,50 €",
        "💳 Mono: 1 000,00 ₴",
    ]


async def test_the_second_time_nothing_is_asked(chat: Chat) -> None:
    await chat.send("12.5 obed cash")
    await chat.tap("🛒 Groceries")
    await chat.tap("Fruit")

    # Same note, so the same category; no wallet, so the one used last.
    answer = await details(chat, "3 Obed")

    assert answer[2:6] == ["➖ Expense: 3,00 €", "Fruit", "💵 Pocket", TODAY]
    assert EN.delete in chat.labels


async def test_currency_chooses_the_wallet(chat: Chat) -> None:
    assert "💳 Mono" in await details(chat, "600 грн lunch")
    assert "💳 Tatra" in await details(chat, "5€ lunch")


async def test_no_wallet_in_the_currency(dispatcher: Dispatcher, services: Services) -> None:
    await register(services, 8)
    chat = Chat(dispatcher, telegram_id=8)
    await add_wallet(chat, "Tatra")

    assert await chat.send("600 грн lunch") == [EN.no_wallet_in_currency]


@pytest.mark.parametrize("text", ["5 lunch", "/expense", EN.menu_income])
async def test_a_wallet_comes_first(dispatcher: Dispatcher, services: Services, text: str) -> None:
    await register(services, 8)
    chat = Chat(dispatcher, telegram_id=8)

    assert await chat.send(text) == [EN.no_wallets]
    assert chat.labels == [EN.add_wallet]


async def test_menu_buttons_ask_for_a_line(chat: Chat) -> None:
    assert await chat.send(EN.menu_expense) == [EN.ask_expense]
    assert await chat.send("lunch") == [EN.bad_entry]
    assert await chat.send("0") == ["The amount must be more than zero."]
    assert "➖ Expense: 5,00 €" in await details(chat, "5")

    assert await chat.send(EN.menu_income) == [EN.ask_income]
    assert (await details(chat, "900 salary"))[2:] == [
        "➕ Income: 900,00 €",
        "💳 Tatra",
        TODAY,
        "📝 salary",
    ]
    assert (await balances(chat))[0] == "💳 Tatra: 995,00 €"
    # The dialog is over, so a number is an expense again.
    assert "➖ Expense: 1,00 €" in await details(chat, "1")


async def test_unclear_number_is_not_saved(chat: Chat) -> None:
    assert await chat.send("1,250 rent") == [EN.bad_entry]
    assert await chat.send("/history") == [EN.no_history]


async def test_everything_can_be_corrected(chat: Chat) -> None:
    yesterday = today() - datetime.timedelta(days=1)
    await chat.send("12.5 lunch")
    await chat.tap(EN.back)

    await chat.tap(EN.edit_amount)
    assert await chat.send("a lot") == [EN.bad_amount]
    assert "➖ Expense: 20,00 €" in await details(chat, "20")
    await chat.tap(EN.edit_wallet)
    assert chat.labels == ["💵 Pocket", "💳 Mono", EN.back]
    await chat.tap("💵 Pocket")
    await chat.tap(EN.edit_date)
    await chat.tap(EN.yesterday)
    await chat.tap(EN.edit_note)
    await chat.send("dinner")
    await chat.tap(EN.edit_category)
    [answer] = await chat.tap("🍽")

    assert plain(answer).splitlines() == [
        "➖ Expense: 20,00 €",
        "🍽 Eating out",
        "💵 Pocket",
        f"📅 {yesterday:%d.%m.%Y}",
        "📝 dinner",
    ]
    await chat.tap(EN.edit_note)
    [answer] = await chat.tap(EN.remove_note)
    assert "📝" not in answer
    assert (await balances(chat))[:2] == ["💳 Tatra: 100,00 €", "💵 Pocket: 30,00 €"]


async def test_date_can_be_typed(chat: Chat) -> None:
    await chat.send("5 lunch")
    await chat.tap(EN.back)
    await chat.tap(EN.edit_date)

    assert await chat.send("some day") == [EN.bad_date]
    assert await chat.send("1.1.2999") == [
        "The date cannot be in the future or before the year 2000."
    ]
    assert "📅 31.01.2026" in await details(chat, "31.01.2026")


async def test_expense_is_split_between_wallets(chat: Chat) -> None:
    await chat.send("30 dinner tatra")
    await chat.tap(EN.back)

    await chat.tap(EN.split)
    # Not the wallet that pays already, nor the one in another currency.
    assert chat.labels == ["💵 Pocket", EN.back]
    [question] = await chat.tap("💵 Pocket")
    assert question.endswith("How much did Pocket pay?")
    assert await chat.send("30") == ["The other wallets must pay less than the whole expense."]
    answer = await details(chat, "12")

    assert answer[0] == "➖ Expense: 30,00 €"
    assert answer[2:4] == ["💳 Tatra: -18,00 €", "💵 Pocket: -12,00 €"]
    assert await chat.tap(EN.split) == [EN.no_wallet_to_split]
    assert (await balances(chat))[:2] == ["💳 Tatra: 82,00 €", "💵 Pocket: 38,00 €"]


async def test_delete(chat: Chat) -> None:
    await chat.send("5 lunch")
    await chat.tap(EN.back)
    delete = next(b.callback_data for b in chat.buttons if b.text == EN.delete) or ""

    [answer] = await chat.tap(EN.delete)

    assert answer.startswith(EN.deleted)
    assert await chat.tap_data(delete) == ["This record no longer exists."]
    assert await chat.send("/history") == [EN.no_history]
    assert (await balances(chat))[0] == "💳 Tatra: 100,00 €"


async def test_history_has_pages(chat: Chat) -> None:
    for number in range(1, 13):
        await chat.send(f"{number} thing{number}")
    await chat.send(EN.menu_income)
    await chat.send(f"900 {'long ' * 20}")

    assert await chat.send(EN.menu_history) == [EN.history]
    assert plain(chat.labels[0]) == f"{today():%d.%m}  +900,00 €  long long long long l…"
    assert plain(chat.labels[1]) == f"{today():%d.%m}  -12,00 €  thing12"
    assert len(chat.labels) == 11
    await chat.tap(EN.older)
    assert [label.split()[-1] for label in chat.labels[:3]] == ["thing3", "thing2", "thing1"]
    [opened] = await chat.tap(f"{today():%d.%m}")
    assert "📝 thing3" in opened
    await chat.tap_data("history:10")
    await chat.tap(EN.newer)
    assert chat.labels[-1] == EN.older


async def test_transactions_of_another_user_are_not_reachable(
    chat: Chat, dispatcher: Dispatcher, services: Services
) -> None:
    await chat.send("5 lunch")
    await chat.tap(EN.back)
    stranger = Chat(dispatcher, telegram_id=8)
    await register(services, 8)

    for button in chat.buttons:
        assert await stranger.tap_data(button.callback_data or "") == [
            "This record no longer exists."
        ]


async def test_a_later_step_leaves_the_question(chat: Chat) -> None:
    await chat.send("5 lunch")
    await chat.tap(EN.back)
    await chat.tap(EN.edit_amount)
    await chat.tap(EN.back)

    # A new expense, not the new amount of the old one.
    assert (await chat.send("7"))[0].startswith(EN.saved)


async def test_ukrainian(chat: Chat) -> None:
    await chat.send(EN.menu_language)
    await chat.tap("Українська")

    answer = await details(chat, "12,50 обід готівка")

    assert answer[2:5] == ["➖ Витрата: 12,50 €", UK.no_category, "💵 Pocket"]
