import asyncio
import datetime

import pytest
from aiogram import Dispatcher
from aiogram.exceptions import TelegramForbiddenError, TelegramNetworkError
from aiogram.methods import SendMessage
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hroshyky.bot.utils.receipt_news import tell_news, tell_news_forever
from hroshyky.bot.utils.texts import EN, UK
from hroshyky.domains.bills.models import ReceiptLookup
from hroshyky.domains.bills.service import RETRY_DELAYS
from hroshyky.domains.services import Services
from hroshyky.domains.transactions.service import today
from tests.bot.chat import Chat, add_wallet, plain
from tests.conftest import register
from tests.receipts import OFFLINE, RECEIPT_ID, FakeEkasa, payload, photo

Sessions = async_sessionmaker[AsyncSession]


@pytest.fixture
async def chat(chat: Chat) -> Chat:
    await add_wallet(chat, "Tatra", "100")
    await add_wallet(chat, "Pocket", "50", icon="💵")
    return chat


async def worker(session_factory: Sessions) -> None:
    """The next attempt of the worker, without the wait."""
    async with session_factory() as session:
        await session.execute(
            update(ReceiptLookup).values(next_attempt_at=datetime.datetime.now(datetime.UTC))
        )
        await session.commit()
        await Services.from_session(session).bills.retry_next()


async def news(chat: Chat, session_factory: Sessions) -> list[str]:
    """What the bot writes by itself."""
    before = len(chat.telegram.calls)
    async with session_factory() as session:
        await tell_news(chat.bot, Services.from_session(session))
    calls = chat.telegram.calls[before:]
    return [plain(call.text) for call in calls if isinstance(call, SendMessage)]


async def test_photo_becomes_an_expense(chat: Chat, ekasa: FakeEkasa) -> None:
    ekasa.receipts[RECEIPT_ID] = payload(
        ("K", "Rožok", 2, 0.26), ("K", "Mrkva", 0.35, 0.35), ("K", "Káva", 1, 5), ("Z", "-", 1, -1)
    )

    [answer] = await chat.send_photo(photo())

    assert plain(answer).splitlines() == [
        EN.saved,
        "",
        "➖ Expense: 4,61 €",
        EN.no_category,
        "💳 Tatra",
        "📅 02.04.2026",
        "📝 Lidl",
        "🧾 Items on the receipt: 3",
        "",
        "• Rožok, 2 pcs: 0,26 €",
        "• Mrkva, 0,35 kg: 0,35 €",
        "• Káva: 4,00 € (discount 1,00 €)",
        "",
        EN.ask_category,
    ]
    await chat.tap("🛒")
    await chat.tap("🛒")
    [items] = await chat.tap(EN.show_items)
    assert "• Rožok, 2 pcs: 0,26 €" in plain(items)
    [back] = await chat.tap(EN.back)
    assert "Rožok" not in back

    # The next receipt from the same shop has the same category.
    other = RECEIPT_ID.replace("0", "1")
    ekasa.receipts[other] = payload()
    [answer] = await chat.send(other)
    assert "🛒 Groceries" in answer
    assert EN.ask_category not in answer


async def test_photo_sent_as_a_file(chat: Chat, ekasa: FakeEkasa) -> None:
    ekasa.receipts[RECEIPT_ID] = payload()

    [answer] = await chat.send_file("receipt.jpg", photo(bend=0.4), type="image/jpeg")

    assert answer.startswith(EN.saved)
    assert await chat.send_file("a.png", b"", 21 * 1024 * 1024, "image/png") == [EN.photo_too_large]


async def test_photo_without_a_code(chat: Chat) -> None:
    assert await chat.send_photo(photo("https://example.com")[:2000]) == [EN.no_receipt_code]


async def test_second_scan_shows_the_expense(chat: Chat, ekasa: FakeEkasa) -> None:
    ekasa.receipts[RECEIPT_ID] = payload()
    await chat.send(RECEIPT_ID)

    [answer] = await chat.send(RECEIPT_ID)

    assert answer.startswith(EN.receipt_already_saved)
    await chat.send("/history")
    assert len(chat.labels) == 1


async def test_receipt_leaves_a_dialog(chat: Chat, ekasa: FakeEkasa) -> None:
    ekasa.receipts[RECEIPT_ID] = payload()
    await chat.send("/wallets")
    await chat.tap(EN.add_wallet)

    [answer] = await chat.send(RECEIPT_ID)

    assert answer.startswith(EN.saved)
    assert (await chat.send("5 lunch"))[0].startswith(EN.saved)


async def test_long_receipt_fits_into_a_message(chat: Chat, ekasa: FakeEkasa) -> None:
    ekasa.receipts[RECEIPT_ID] = payload(
        *[("K", f"Vec {n} {'x' * 14}", 1, 1.0) for n in range(200)]
    )

    [answer] = await chat.send(RECEIPT_ID)

    assert len(answer) < 4096
    assert "… and " in answer


async def test_receipt_needs_a_wallet_in_euros(dispatcher: Dispatcher, services: Services) -> None:
    await register(services, 8)
    chat = Chat(dispatcher, telegram_id=8)
    await add_wallet(chat, "Mono", currency="UAH")

    [answer] = await chat.send(RECEIPT_ID)

    assert "Add a wallet in euros" in answer


async def test_receipt_that_appears_later(
    chat: Chat, ekasa: FakeEkasa, session_factory: Sessions
) -> None:
    [answer] = await chat.send(RECEIPT_ID)
    assert answer == f"{EN.receipt_not_found}\n\n{EN.check_typed_code}"
    assert chat.labels == [EN.enter_total, EN.cancel_lookup]
    await worker(session_factory)
    assert await news(chat, session_factory) == []

    ekasa.receipts[RECEIPT_ID] = payload()
    await worker(session_factory)

    [message] = await news(chat, session_factory)
    assert message.startswith(EN.receipt_found_later)
    assert "➖ Expense: 0,61 €" in message
    assert await news(chat, session_factory) == []


async def test_total_is_entered_while_waiting(
    chat: Chat, ekasa: FakeEkasa, session_factory: Sessions
) -> None:
    ekasa.down = True
    assert await chat.send_photo(photo()) == [EN.receipt_unavailable]
    enter_total = next(b.callback_data for b in chat.buttons if b.text == EN.enter_total) or ""
    await chat.tap(EN.enter_total)
    assert await chat.send("a lot") == [EN.bad_amount]
    [answer] = await chat.send("0,60")
    assert f"📅 {today():%d.%m.%Y}" in answer
    await chat.tap("🍽")

    ekasa.down = False
    ekasa.receipts[RECEIPT_ID] = payload()
    await worker(session_factory)

    [message] = await news(chat, session_factory)
    assert message.splitlines()[2:9] == [
        "➖ Expense: 0,60 €",
        "🍽 Eating out",
        "💳 Tatra",
        "📅 02.04.2026",
        "📝 Lidl",
        "🧾 Items on the receipt: 2",
        "⚠️ The receipt has another total: 0,61 €",
    ]
    await chat.tap_data(enter_total)
    assert await chat.send("5") == ["I'm no longer looking for this receipt. It may be in History."]


async def test_offline_receipt_needs_no_total(chat: Chat) -> None:
    [answer] = await chat.send_photo(photo(OFFLINE))

    assert plain(answer).startswith(f"{EN.receipt_not_found}\n\n➖ Expense: 12,34 €")


async def test_cancelled_lookup(chat: Chat, ekasa: FakeEkasa, session_factory: Sessions) -> None:
    await chat.send(RECEIPT_ID)
    assert await chat.tap(EN.cancel_lookup) == [EN.lookup_cancelled]

    ekasa.receipts[RECEIPT_ID] = payload()
    await worker(session_factory)

    assert await news(chat, session_factory) == []


async def test_receipt_that_never_appears(chat: Chat, session_factory: Sessions) -> None:
    await chat.send(EN.menu_language)
    await chat.tap("Українська")
    await chat.send(RECEIPT_ID)
    for _ in RETRY_DELAYS:
        await worker(session_factory)

    [message] = await news(chat, session_factory)

    assert message == UK.receipt_never_found.format(date=f"{today():%d.%m.%Y}")


async def test_news_wait_until_telegram_is_back(
    chat: Chat, ekasa: FakeEkasa, session_factory: Sessions
) -> None:
    await chat.send(RECEIPT_ID)
    ekasa.receipts[RECEIPT_ID] = payload()
    await worker(session_factory)
    method = SendMessage(chat_id=7, text="")

    chat.telegram.error = TelegramNetworkError(method, "offline")
    task = asyncio.create_task(tell_news_forever(chat.bot, session_factory, interval=0.01))
    await asyncio.sleep(0.3)
    assert not task.done()
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    # Somebody who has blocked the bot is not asked again.
    chat.telegram.error = TelegramForbiddenError(method, "blocked")
    assert len(await news(chat, session_factory)) == 1
    chat.telegram.error = None
    assert await news(chat, session_factory) == []
