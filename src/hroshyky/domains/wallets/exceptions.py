from hroshyky.core.exceptions import DomainError


class WalletNotFoundError(DomainError):
    pass


class WalletArchivedError(DomainError):
    pass


class WalletNameTakenError(DomainError):
    pass


class InvalidWalletNameError(DomainError):
    pass
