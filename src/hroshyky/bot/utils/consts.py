from datetime import timedelta
from typing import Final

from hroshyky.domains.wallets.enums import Currency, WalletType

# An unfinished dialog is forgotten after this time.
DIALOG_LIFETIME: Final[timedelta] = timedelta(days=1)
RECEIPT_NEWS_INTERVAL_SECONDS: Final[float] = 30.0
# https://core.telegram.org/bots/api#getfile
MAX_PHOTO_SIZE: Final[int] = 20 * 1024 * 1024

HISTORY_PAGE_SIZE: Final[int] = 10
LABEL_LENGTH: Final[int] = 40
# Telegram takes 4096 characters in a message.
MESSAGE_LENGTH: Final[int] = 4000
# The items of a bill are not alone in their message.
ITEMS_LENGTH: Final[int] = 3000
REVIEW_LINE_LENGTH: Final[int] = 300

NBSP: Final[str] = "\N{NO-BREAK SPACE}"
SYMBOLS: Final[dict[Currency, str]] = {Currency.EUR: "€", Currency.UAH: "₴"}
WALLET_ICONS: Final[dict[WalletType, str]] = {
    WalletType.CARD: "💳",
    WalletType.CASH: "💵",
    WalletType.OTHER: "👛",
}

# What people write after an amount.
CURRENCY_WORDS: Final[dict[str, Currency]] = {
    "€": Currency.EUR,
    "eur": Currency.EUR,
    "євро": Currency.EUR,
    "₴": Currency.UAH,
    "uah": Currency.UAH,
    "грн": Currency.UAH,
}
# What people call a wallet instead of its name.
WALLET_TYPE_WORDS: Final[dict[WalletType, set[str]]] = {
    WalletType.CASH: {"cash", "готівка", "готівкою", "нал", "налік"},
    WalletType.CARD: {"card", "картка", "карткою"},
}
