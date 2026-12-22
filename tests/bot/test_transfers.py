import pytest

from hroshyky.bot.utils.texts import EN
from tests.bot.chat import Chat, add_wallet, plain


@pytest.fixture
async def chat(chat: Chat) -> Chat:
    await add_wallet(chat, "Tatra", "100")
    await add_wallet(chat, "Pocket", "5", icon="💵")
    await add_wallet(chat, "Mono", "0", currency="UAH")
    return chat


async def balances(chat: Chat) -> list[str]:
    await chat.send("/wallets")
    return [plain(label) for label in chat.labels if ":" in label]


async def test_transfer(chat: Chat) -> None:
    assert await chat.send(EN.menu_transfer) == [EN.ask_source]
    await chat.tap("💳 Tatra")
    assert chat.labels == ["💵 Pocket", "💳 Mono", EN.cancel]
    [question] = await chat.tap("💵 Pocket")
    assert question == "Tatra → Pocket. How much EUR leaves Tatra?"
    assert await chat.send("0") == ["The amount must be more than zero."]
    [answer] = await chat.send("40")

    assert plain(answer).splitlines()[2:5] == [
        "🔁 Transfer",
        "💳 Tatra: -40,00 €",
        "💵 Pocket: +40,00 €",
    ]
    assert chat.labels == [EN.edit_date, EN.edit_note, EN.delete]
    assert await balances(chat) == ["💳 Tatra: 60,00 €", "💵 Pocket: 45,00 €", "💳 Mono: 0,00 ₴"]
    await chat.send("/history")
    assert plain(chat.labels[0]).endswith("  40,00 €  Tatra → Pocket")


async def test_transfer_between_currencies(chat: Chat) -> None:
    await chat.send("/transfer")
    await chat.tap("💳 Tatra")
    await chat.tap("💳 Mono")
    assert await chat.send("0") == ["The amount must be more than zero."]
    assert await chat.send("10") == ["How much UAH arrived in Mono?"]
    assert await chat.send("lots") == [EN.bad_amount]
    await chat.send("488,50")

    assert await balances(chat) == ["💳 Tatra: 90,00 €", "💵 Pocket: 5,00 €", "💳 Mono: 488,50 ₴"]


async def test_double_tap_does_not_choose_the_same_wallet_twice(chat: Chat) -> None:
    await chat.send("/transfer")
    source = chat.buttons[0].callback_data or ""

    await chat.tap_data(source)

    assert await chat.tap_data(source) == [EN.outdated_button]


async def test_one_wallet_is_not_enough(chat: Chat) -> None:
    for name in ("💵 Pocket", "💳 Mono"):
        await chat.send("/wallets")
        await chat.tap(name)
        await chat.tap(EN.archive)

    assert await chat.send("/transfer") == [EN.transfer_needs_wallets]
