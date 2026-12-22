import io

import numpy as np
import pytest
import zxingcpp
from PIL import Image

from hroshyky.domains.bills.qr import find_receipt_code
from tests.receipts import OFFLINE, RECEIPT_ID, photo


def text_in(picture: bytes) -> str | None:
    code = find_receipt_code(picture)
    return code.text if code else None


def test_flat_code() -> None:
    assert text_in(photo()) == RECEIPT_ID


@pytest.mark.parametrize("text", [RECEIPT_ID, OFFLINE])
@pytest.mark.parametrize("bend", [-0.4, 0.4])
@pytest.mark.parametrize("quarter_turns", [0, 1])
def test_code_on_curled_paper(text: str, bend: float, quarter_turns: int) -> None:
    curled = photo(text, bend, quarter_turns)
    # An ordinary decoder is not enough for these.
    assert not zxingcpp.read_barcodes(Image.open(io.BytesIO(curled)))

    assert text_in(curled) == text


def test_another_code_is_passed_over() -> None:
    advertisement, receipt = (
        Image.open(io.BytesIO(photo(text, bend)))
        for text, bend in (("https://example.com", 0), (RECEIPT_ID, 0.4))
    )
    both = Image.new("L", (advertisement.width + receipt.width, receipt.height), 90)
    both.paste(advertisement, (0, 0))
    both.paste(receipt, (advertisement.width, 0))
    file = io.BytesIO()
    both.save(file, "JPEG")

    assert text_in(file.getvalue()) == RECEIPT_ID


def test_no_code() -> None:
    file = io.BytesIO()
    noise = np.random.default_rng(1).integers(0, 255, (300, 300), dtype=np.uint8)
    Image.fromarray(noise).save(file, "PNG")

    assert text_in(file.getvalue()) is None


def test_file_that_is_not_a_picture() -> None:
    assert text_in(b"%PDF-1.7") is None
    assert text_in(photo()[:500]) is None


def test_picture_that_would_fill_the_memory() -> None:
    file = io.BytesIO()
    Image.new("1", (20_000, 20_000)).save(file, "PNG")

    assert text_in(file.getvalue()) is None
