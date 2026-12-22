from collections.abc import Sequence
from enum import StrEnum

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from hroshyky.bot.keyboards.common import with_cancel
from hroshyky.bot.utils.formatting import wallet_title
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.wallets.models import Wallet


class TransferSide(StrEnum):
    SOURCE = "source"
    TARGET = "target"


class TransferChoice(CallbackData, prefix="transfer"):
    # Without the side, a double tap would choose the same wallet for both.
    side: TransferSide
    wallet_id: int


def wallets(wallets: Sequence[Wallet], side: TransferSide, t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for wallet in wallets:
        builder.button(
            text=wallet_title(wallet), callback_data=TransferChoice(side=side, wallet_id=wallet.id)
        )
    return with_cancel(builder, t, *[1] * len(wallets))
