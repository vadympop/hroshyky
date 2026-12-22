"""Made-up receipts. Real ones must never get into the repository."""

import io

import cv2
import numpy as np
import zxingcpp
from PIL import Image

RECEIPT_ID = "O-0123456789ABCDEF0123456789ABCDEF"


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
