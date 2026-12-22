from datetime import timedelta
from typing import Final

from aiohttp import ClientTimeout

# https://bank.gov.ua/en/open-data/api-dev
NBU_URL: Final[str] = "https://bank.gov.ua/NBU_Exchange/exchange_site"
NBU_TIMEOUT: Final[ClientTimeout] = ClientTimeout(total=30)

# How old a rate can be when there is none for the day itself, for example on a holiday.
MAX_RATE_AGE: Final[timedelta] = timedelta(days=14)
