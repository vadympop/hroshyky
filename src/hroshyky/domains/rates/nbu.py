"""Asks the National Bank of Ukraine for its official rates of the euro.

The European Central Bank, whose rates are more usual, has none for the hryvnia.
"""

import datetime
import json
import logging
from decimal import Decimal
from functools import partial

import aiohttp

from hroshyky.domains.rates.consts import NBU_TIMEOUT, NBU_URL

logger = logging.getLogger(__name__)

_loads = partial(json.loads, parse_float=Decimal, parse_int=Decimal)


class NbuUnavailableError(Exception):
    """No answer, or one that makes no sense."""


class Nbu:
    async def find(self, first: datetime.date, last: datetime.date) -> dict[datetime.date, Decimal]:
        """How many hryvnias one euro was on each day of a period."""
        url = (
            f"{NBU_URL}?start={first:%Y%m%d}&end={last:%Y%m%d}"
            "&valcode=eur&sort=exchangedate&order=asc&json"
        )
        try:
            async with (
                aiohttp.ClientSession(timeout=NBU_TIMEOUT, trust_env=True) as session,
                session.get(url) as response,
            ):
                response.raise_for_status()
                # Whatever type the bank says it is, only the content matters.
                answer = await response.json(loads=_loads, content_type=None)
            return {
                datetime.datetime.strptime(day["exchangedate"], "%d.%m.%Y").date(): (
                    day["rate"] / day["units"]
                )
                for day in answer
            }
        except (aiohttp.ClientError, TimeoutError, ArithmeticError, LookupError) as error:
            logger.warning("The National Bank of Ukraine is unavailable: %r", error)
            raise NbuUnavailableError from error
        except (TypeError, ValueError) as error:
            logger.warning("The National Bank of Ukraine gave an unexpected answer: %r", error)
            raise NbuUnavailableError from error
