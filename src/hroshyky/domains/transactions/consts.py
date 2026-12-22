from typing import Final
from zoneinfo import ZoneInfo

NOTE_MAX_LENGTH: Final[int] = 255
FIRST_YEAR: Final[int] = 2000
# The same for everybody until users can choose their own.
TIMEZONE: Final[ZoneInfo] = ZoneInfo("Europe/Bratislava")
