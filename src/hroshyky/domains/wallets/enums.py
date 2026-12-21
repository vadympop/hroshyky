from enum import StrEnum


class Currency(StrEnum):
    EUR = "EUR"
    UAH = "UAH"


class WalletType(StrEnum):
    CARD = "card"
    CASH = "cash"
    OTHER = "other"
