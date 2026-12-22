"""Made-up receipts. Real ones must never get into the repository."""

import io
from collections.abc import Awaitable, Callable
from typing import Any

import cv2
import numpy as np
import zxingcpp
from PIL import Image

from hroshyky.domains.bills.ekasa import EkasaUnavailableError
from hroshyky.domains.bills.receipt import ReceiptCode

RECEIPT_ID = "O-0123456789ABCDEF0123456789ABCDEF"
# From a till without a connection: the 26th of December 2025, 12.34 euros.
OFFLINE = "01234567-89ABCDEF-01234567-89ABCDEF-01234567:88812345678900001:251226093000:15:12.34"


def photo(text: str = RECEIPT_ID, bend: float = 0, quarter_turns: int = 0) -> bytes:
    """A JPEG of a QR code on a table. `bend` curls the paper like a roll of receipts does."""
    code = zxingcpp.create_barcode(text, zxingcpp.BarcodeFormat.QRCode, ec_level="M")
    modules = np.array(zxingcpp.write_barcode_to_image(code, add_quiet_zones=False))
    shades = np.where(modules < 128, 40, 230).repeat(8, axis=0).repeat(8, axis=1)
    side = len(shades)
    paper = np.pad(shades, side // 2, constant_values=230).astype(np.uint8)

    y, x = np.mgrid[0 : 2 * side, 0 : 2 * side].astype(np.float32) / side - 1
    source_x = (x + 1) * side
    source_y = (y + bend * x * x + 1) * side
    picture = cv2.remap(paper, source_x, source_y, cv2.INTER_LINEAR, borderValue=(90,))
    picture = cv2.GaussianBlur(np.rot90(picture, quarter_turns), (0, 0), 2)
    file = io.BytesIO()
    Image.fromarray(picture.astype(np.uint8)).save(file, "JPEG", quality=80)
    return file.getvalue()


def payload(*items: tuple[str, str, float, float], **changes: Any) -> dict[str, Any]:
    """A receipt as eKasa returns it. An item is a type, a name, a quantity and a line total."""
    items = items or (("K", "Rožok", 2, 0.26), ("K", "Mrkva", 0.35, 0.35))
    return {
        "receiptId": RECEIPT_ID,
        "issueDate": "02.04.2026 23:30:00",
        "totalPrice": round(sum(price for *_, price in items), 2),
        "organization": {"name": "Lidl Slovenská republika, s.r.o.", "ico": "00000000"},
        "items": [
            {
                "itemType": type_,
                "name": f"{name:20}",
                "quantity": quantity,
                "price": price,
                "vatRate": 19.0,
            }
            for type_, name, quantity, price in items
        ],
        **changes,
    }


class FakeEkasa:
    """Knows the receipts that a test gives it, by their codes."""

    def __init__(self) -> None:
        self.receipts: dict[str, dict[str, Any]] = {}
        self.down = False
        self.questions = 0
        # Runs once, while the next question waits for its answer.
        self.meanwhile: Callable[[], Awaitable[object]] | None = None

    async def find(self, code: ReceiptCode) -> dict[str, Any] | None:
        self.questions += 1
        meanwhile, self.meanwhile = self.meanwhile, None
        if meanwhile:
            await meanwhile()
        if self.down:
            raise EkasaUnavailableError
        return self.receipts.get(code.text)
