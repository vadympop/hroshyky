from hroshyky.core.exceptions import DomainError


class TransactionNotFoundError(DomainError):
    pass


class InvalidAmountError(DomainError):
    """Zero or less. The type of a transaction gives the sign, not the user."""


class InvalidDateError(DomainError):
    pass


class InvalidNoteError(DomainError):
    pass


class SameWalletError(DomainError):
    """A transfer or a split needs two different wallets."""
