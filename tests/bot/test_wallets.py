import asyncio
from decimal import Decimal

import pytest
from aiogram import Dispatcher
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.methods import AnswerCallbackQuery, GetMe

from hroshyky.bot.utils.texts import EN
from hroshyky.domains.services import Services
from hroshyky.domains.users.models import User
from hroshyky.domains.wallets.enums import Currency, WalletType
from tests.bot.chat import Chat, add_wallet, plain
from tests.conftest import register


async def test_new_user_creates_a_wallet_and_sees_its_balance(
    chat: Chat, services: Services
) -> None:
    assert await chat.send(EN.menu_wallets) == [EN.no_wallets]
    assert await chat.tap(EN.add_wallet) == [EN.ask_name]
    assert await chat.send("Mono") == [EN.ask_type]
    assert await chat.tap("💵") == [EN.ask_currency]
    assert await chat.tap("UAH") == [EN.ask_opening_balance]
    [created] = await chat.send("1 250,5")
    assert plain(created) == "Wallet added.\n\n💵 Mono\n\nBalance: 1 250,50 ₴"

    assert await chat.send(EN.menu_wallets) == [EN.wallets]
    assert [plain(label) for label in chat.labels] == ["💵 Mono: 1 250,50 ₴", EN.add_wallet]

    user = await services.users.get_by_telegram_id(7)
    assert user is not None
    [wallet] = await services.wallets.list_active(user.id)
    assert (wallet.type, wallet.currency) == (WalletType.CASH, Currency.UAH)


async def test_balance_includes_transactions(chat: Chat, services: Services) -> None:
    await add_wallet(chat, "Mono", "100")
    user = await services.users.get_by_telegram_id(7)
    assert user is not None
    [wallet] = await services.wallets.list_active(user.id)
    await services.transactions.add_expense(user.id, wallet.id, Decimal("12.50"))

    await chat.send("/wallets")
    assert plain(chat.labels[0]) == "💳 Mono: 87,50 €"
    [details] = await chat.tap("💳 Mono")
    assert plain(details) == "💳 Mono\n\nBalance: 87,50 €"


async def test_balance_can_be_corrected(chat: Chat) -> None:
    await add_wallet(chat, "Pocket", "30")
    [question] = await chat.tap(EN.set_balance)
    assert question.startswith("How much is really in Pocket now?")
    assert await chat.send("a bit") == [EN.bad_amount]
    [answer] = await chat.send("23,40")
    assert plain(answer) == "Balance corrected.\n\n💳 Pocket\n\nBalance: 23,40 €"

    await chat.tap(EN.set_balance)
    assert (await chat.send("23.4"))[0].startswith(EN.balance_was_right)

    await chat.send("/history")
    assert [plain(label).split("  ")[1:] for label in chat.labels] == [
        ["-6,60 €", "⚖️ Balance correction"]
    ]


async def test_wallet_can_start_from_zero(chat: Chat) -> None:
    await chat.send("/wallets")
    await chat.tap(EN.add_wallet)
    await chat.send("Tatra")
    await chat.tap("💳")
    await chat.tap("EUR")

    [created] = await chat.tap(EN.zero_balance)

    assert plain(created).endswith("Balance: 0,00 €")


async def test_wrong_answers_can_be_corrected(chat: Chat) -> None:
    await add_wallet(chat, "Tatra")
    await chat.send("/wallets")
    await chat.tap(EN.add_wallet)

    assert await chat.send("x" * 33) == ["A name must be 1 to 32 characters long."]
    assert await chat.send("tatra") == [
        "You already have a wallet with this name. Choose another one."
    ]
    assert await chat.send("/walets") == [EN.not_understood]
    assert await chat.send("Mono") == [EN.ask_type]
    await chat.tap("💳")
    await chat.tap("EUR")
    assert await chat.send("a lot") == [EN.bad_amount]
    assert (await chat.send("5"))[0].startswith(EN.wallet_created)


@pytest.mark.parametrize(
    "leave", ["/cancel", "/start", "/categories", EN.menu_wallets, EN.menu_language]
)
async def test_commands_and_menu_leave_the_dialog(chat: Chat, leave: str) -> None:
    await chat.send("/wallets")
    await chat.tap(EN.add_wallet)

    await chat.send(leave)

    assert await chat.send("Mono") == [EN.not_understood]


async def test_a_later_menu_button_is_not_taken_for_a_name(
    dispatcher: Dispatcher, owner: User
) -> None:
    chat = Chat(dispatcher, telegram_id=1000)
    await chat.send("/wallets")
    await chat.tap(EN.add_wallet)

    [answer] = await chat.send(EN.menu_invitations)

    assert answer.startswith(EN.invitations)


async def test_cancel_button(chat: Chat) -> None:
    await chat.send("/wallets")
    await chat.tap(EN.add_wallet)

    assert await chat.tap(EN.cancel) == [EN.cancelled]
    assert await chat.send("Mono") == [EN.not_understood]


async def test_archive_and_restore(chat: Chat) -> None:
    await add_wallet(chat, "Tatra")
    [archived] = await chat.tap(EN.archive)
    assert archived.endswith(EN.archived_mark)

    assert await chat.send("/wallets") == [EN.no_wallets]
    assert chat.labels == [EN.add_wallet, "🗄 Archive (1)"]
    assert await chat.tap("🗄") == [EN.archived_title]
    await chat.tap("💳 Tatra")
    await chat.tap(EN.restore)

    assert await chat.send("/wallets") == [EN.wallets]
    assert len(chat.labels) == 2


async def test_restore_with_a_taken_name(chat: Chat) -> None:
    await add_wallet(chat, "Tatra")
    await chat.tap(EN.archive)
    restore = next(b.callback_data for b in chat.buttons if b.text == EN.restore)
    await add_wallet(chat, "Tatra")

    assert await chat.tap_data(restore or "") == [
        "You already have a wallet with this name. Choose another one."
    ]


async def test_wallet_of_another_user_is_not_reachable(
    chat: Chat, dispatcher: Dispatcher, services: Services
) -> None:
    await add_wallet(chat, "Tatra")
    archive = next(b.callback_data for b in chat.buttons if b.text == EN.archive) or ""
    stranger = Chat(dispatcher, telegram_id=8)
    await register(services, 8)

    for data in (archive, archive.replace("archive", "view")):
        assert await stranger.tap_data(data) == ["There is no such wallet."]
    assert await chat.send("/wallets") == [EN.wallets]


async def test_double_tap_creates_one_wallet(chat: Chat) -> None:
    await chat.send("/wallets")
    await chat.tap(EN.add_wallet)
    await chat.send("Mono")
    await chat.tap("💳")
    await chat.tap("EUR")

    await asyncio.gather(chat.tap(EN.zero_balance), chat.tap(EN.zero_balance))

    await chat.send("/wallets")
    assert len(chat.labels) == 2


@pytest.mark.parametrize("data", ["wallet_type:card", "wallets:nonsense", "wallet:view:x", "old"])
async def test_buttons_that_no_longer_fit(chat: Chat, data: str) -> None:
    assert await chat.tap_data(data) == [EN.outdated_button]


async def test_tapping_the_same_button_twice_is_not_an_error(chat: Chat) -> None:
    await chat.send("/wallets")
    chat.telegram.error = TelegramBadRequest(GetMe(), "Bad Request: message is not modified")

    await chat.tap_data("wallets:active")

    assert isinstance(chat.telegram.calls[-1], AnswerCallbackQuery)


async def test_unexpected_errors_get_an_answer(
    chat: Chat, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def fail(*_: object) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr("hroshyky.domains.wallets.service.WalletsService.list_active", fail)

    assert await chat.send("/wallets") == [EN.unexpected_error]
    assert "boom" in caplog.text


@pytest.mark.parametrize("text", ["/wallets", "/start"])
async def test_a_user_who_blocked_the_bot_is_not_an_error(chat: Chat, text: str) -> None:
    chat.telegram.error = TelegramForbiddenError(GetMe(), "Forbidden: bot was blocked by the user")

    # Must not raise: Telegram would keep sending the update again.
    await chat.send(text)
