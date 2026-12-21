from hroshyky.core.exceptions import DomainError


class InvalidInvitationError(DomainError):
    """Somebody tried to join with a link that lets nobody in."""


class InvitationNotFoundError(DomainError):
    pass


class OwnerOnlyError(DomainError):
    pass
