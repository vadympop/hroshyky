import datetime

import pytest

from hroshyky.bot.utils.texts import EN
from hroshyky.domains.summaries import service as module
from tests.bot.chat import Chat, add_wallet, plain

TODAY = datetime.date(2026, 1, 22)


@pytest.fixture(autouse=True)
def calendar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "today", lambda: TODAY)


@pytest.fixture
async def chat(chat: Chat) -> Chat:
    await add_wallet(chat, "Tatra", "1000")
    await add_wallet(chat, "Mono", "1000", currency="UAH")
    return chat


async def enter(chat: Chat, line: str, date: str, category: str | None = None) -> None:
    await chat.send(line)
    if category:
        await chat.tap(category)
    else:
        await chat.tap(EN.back)
    await chat.tap(EN.edit_date)
    await chat.send(date)


async def test_summary_of_the_current_month(chat: Chat) -> None:
    await enter(chat, "80 shoes", "21.12.2025", "👕 Clothes")
    await enter(chat, "70 a coat", "23.12.2025", "👕 Clothes")
    await enter(chat, "60 boots", "05.01.2026", "👕 Clothes")
    await enter(chat, "40 something", "06.01.2026")
    await enter(chat, "100 грн taxi", "06.01.2026")

    [text] = await chat.send(EN.menu_summary)

    assert plain(text).splitlines() == [
        "📊 January 2026, 1–22",
        "",
        "➖ Spent: 100,00 €",
        "🔺 25 % more than in December 2025, 1–22 (80,00 €)",
        "",
        "👕 Clothes: 60,00 € (60 %)",
        "🗂 No category: 40,00 € (40 %)",
        "",
        "⚠️ Not counted, because the rate is not known yet: 100,00 ₴",
        EN.summary_rates,
    ]
    assert chat.labels == ["« December 2025"]


async def test_other_months(chat: Chat) -> None:
    await enter(chat, "80 shoes", "21.11.2025", "👕 Clothes")
    await enter(chat, "60 boots", "05.12.2025", "👕 Clothes")
    await chat.send("/summary")

    [text] = await chat.tap("« December 2025")

    assert plain(text).splitlines()[:4] == [
        "📊 December 2025",
        "",
        "➖ Spent: 60,00 €",
        "🔻 25 % less than in November (80,00 €)",
    ]
    assert chat.labels == ["« November 2025", "January 2026 »"]
    [text] = await chat.tap("January 2026")
    assert text == f"📊 January 2026, 1–22\n\n{EN.no_summary}"


async def test_summary_leaves_a_dialog(chat: Chat) -> None:
    await chat.send("/transfer")
    [text] = await chat.send("/summary")
    assert EN.no_summary in text
