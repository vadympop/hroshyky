from decimal import Decimal
from typing import Final

CENT: Final[Decimal] = Decimal("0.01")

# https://core.telegram.org/bots/api#setwebhook
TELEGRAM_PORTS: Final[tuple[int, ...]] = (443, 80, 88, 8443)
