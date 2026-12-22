from hroshyky.core.exceptions import DomainError


class UnreadableFileError(DomainError):
    """Not an Excel file, too large, or without a single sheet in the expected layout."""


class NoExchangeRateError(DomainError):
    """A wallet in hryvnias was chosen, and the file has no rate to convert euros with."""
