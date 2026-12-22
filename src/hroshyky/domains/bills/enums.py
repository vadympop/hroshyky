from enum import StrEnum


class BillSource(StrEnum):
    EKASA = "ekasa"
    EXCEL = "excel"


class ItemType(StrEnum):
    SALE = "sale"
    # A discount on the whole bill. One that belongs to an item is saved with the item.
    DISCOUNT = "discount"
    RETURN = "return"
    # Money back for returned bottles and other packaging.
    DEPOSIT_RETURN = "deposit_return"
    VOUCHER = "voucher"
    OTHER = "other"


class Unit(StrEnum):
    PIECE = "piece"
    KILOGRAM = "kg"


class ScanStatus(StrEnum):
    SAVED = "saved"
    ALREADY_SAVED = "already_saved"
    # A new receipt may take up to 96 hours to appear.
    NOT_FOUND = "not_found"
    # eKasa does not answer, so nobody knows if it has the receipt.
    UNAVAILABLE = "unavailable"
