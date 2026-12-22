import io

import numpy as np
import pytest
import zxingcpp
from PIL import Image

from hroshyky.domains.bills.qr import read_qr_codes
from tests.receipts import RECEIPT_ID, photo

OFFLINE = "01234567-89ABCDEF-01234567-89ABCDEF-01234567:88812345678900001:261221093000:15:12.34"


def test_flat_code() -> None:
    assert read_qr_codes(photo()) == [RECEIPT_ID]


@pytest.mark.parametrize("text", [RECEIPT_ID, OFFLINE])
@pytest.mark.parametrize("bend", [-0.4, 0.4])
@pytest.mark.parametrize("quarter_turns", [0, 1])
def test_code_on_curled_paper(text: str, bend: float, quarter_turns: int) -> None:
    curled = photo(text, bend, quarter_turns)
    # An ordinary decoder is not enough for these.
    assert not zxingcpp.read_barcodes(Image.open(io.BytesIO(curled)))

    assert read_qr_codes(curled) == [text]


def test_no_code() -> None:
    file = io.BytesIO()
    noise = np.random.default_rng(1).integers(0, 255, (300, 300), dtype=np.uint8)
    Image.fromarray(noise).save(file, "PNG")

    assert read_qr_codes(file.getvalue()) == []


def test_file_that_is_not_a_picture() -> None:
    assert read_qr_codes(b"%PDF-1.7") == []
    assert read_qr_codes(photo()[:500]) == []


def test_picture_that_would_fill_the_memory() -> None:
    file = io.BytesIO()
    Image.new("1", (20_000, 20_000)).save(file, "PNG")

    assert read_qr_codes(file.getvalue()) == []
