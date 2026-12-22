from hroshyky.core.exceptions import DomainError


class NoEuroWalletError(DomainError):
    """Receipts are in euros, so there must be a wallet to take the money from."""


class EmptyReceiptError(DomainError):
    """The receipt adds up to zero, so no money has moved."""


class LookupNotFoundError(DomainError):
    """The lookup has ended: the receipt was found, or the user has cancelled it."""
