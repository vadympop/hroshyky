from hroshyky.core.exceptions import DomainError


class UnreadableFileError(DomainError):
    """Not an Excel file, too large, or without a single sheet in the expected layout."""
