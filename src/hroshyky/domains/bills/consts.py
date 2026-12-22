from datetime import timedelta
from typing import Final

from aiohttp import ClientTimeout

from hroshyky.domains.bills.enums import ItemType

NAME_MAX_LENGTH: Final[int] = 255
CODE_MAX_LENGTH: Final[int] = 128

EKASA_URL: Final[str] = "https://ekasa.financnasprava.sk/mdu/api/v1/opd/receipt/find"
# It normally answers in a second.
EKASA_TIMEOUT: Final[ClientTimeout] = ClientTimeout(total=15)
# How eKasa marks the lines of a receipt.
EKASA_ITEM_TYPES: Final[dict[str, ItemType]] = {
    "K": ItemType.SALE,
    "Z": ItemType.DISCOUNT,
    "V": ItemType.RETURN,
    "VO": ItemType.DEPOSIT_RETURN,
    "VP": ItemType.VOUCHER,
}

# A till has 96 hours to report a receipt, so the attempts cover a little more than that.
RETRY_DELAYS: Final[tuple[timedelta, ...]] = tuple(
    timedelta(hours=hours) for hours in (0.25, 1, 3, 6, 12, 24, 24, 26)
)

# What fits into memory without trouble. Phone photos have 12 to 50 megapixels.
MAX_PHOTO_PIXELS: Final[int] = 60_000_000
# A larger photo is made smaller: more detail only takes more time.
MAX_PHOTO_SIDE: Final[int] = 2560
# Modules in a side of the codes that hold a receipt ID or the data of an offline receipt.
QR_SIZES: Final[tuple[int, ...]] = (25, 29, 33, 37, 41)
QR_FINDER_SIZE: Final[int] = 7  # The side of a corner square, in modules.
# A photo with a busy background has many places that look a little like a code.
QR_TIME_LIMIT: Final[float] = 8.0  # Seconds.
