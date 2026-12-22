"""Asks the Financial Administration of Slovakia for a receipt.

It is the service behind their own page for checking receipts. It has no documentation, and too
many questions from one address get that address blocked for a while, so ask for one receipt at a
time and keep every answer.
"""

import logging
from typing import Any

import aiohttp

from hroshyky.domains.bills.receipt import ReceiptCode

logger = logging.getLogger(__name__)

URL = "https://ekasa.financnasprava.sk/mdu/api/v1/opd/receipt/find"
# It normally answers in a second.
TIMEOUT = aiohttp.ClientTimeout(total=15)


class EkasaUnavailableError(Exception):
    """No answer, or one that makes no sense. It says nothing about the receipt."""


class Ekasa:
    async def find(self, code: ReceiptCode) -> dict[str, Any] | None:
        """Return the receipt as eKasa describes it, or `None` if it does not know the code."""
        try:
            async with (
                aiohttp.ClientSession(timeout=TIMEOUT, trust_env=True) as session,
                session.post(URL, json=code.query) as response,
            ):
                response.raise_for_status()
                answer = await response.json()
        except (aiohttp.ClientError, TimeoutError, ValueError) as error:
            logger.warning("eKasa is unavailable: %r", error)
            raise EkasaUnavailableError from error
        if not isinstance(answer, dict) or "receipt" not in answer:
            logger.warning("eKasa gave an unexpected answer")
            raise EkasaUnavailableError
        receipt: dict[str, Any] | None = answer["receipt"]
        return receipt
