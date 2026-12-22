import secrets
from datetime import UTC, datetime

from hroshyky.core.database.uow import UoW
from hroshyky.domains.invitations.consts import JOINED_LIMIT, LIFETIME
from hroshyky.domains.invitations.exceptions import InvitationNotFoundError, OwnerOnlyError
from hroshyky.domains.invitations.models import Invitation
from hroshyky.domains.invitations.repository import InvitationsRepository
from hroshyky.domains.users.models import User


class InvitationsService:
    """Creating and cancelling invitations. `UsersService` lets people in with them."""

    def __init__(self, invitations: InvitationsRepository, uow: UoW) -> None:
        self._invitations = invitations
        self._uow = uow

    async def create(self, owner: User) -> Invitation:
        self._check_owner(owner)
        return await self._create(owner.id)

    async def create_for_owner(self) -> Invitation:
        """An invitation that makes its user an owner. Only for commands run on the server."""
        return await self._create(None)

    async def list_open(self, owner: User) -> list[Invitation]:
        self._check_owner(owner)
        return await self._invitations.list_open(owner.id, datetime.now(UTC))

    async def list_joined(self, owner: User) -> list[Invitation]:
        """The latest people who joined, newest first."""
        self._check_owner(owner)
        return await self._invitations.list_used(owner.id, JOINED_LIMIT)

    async def get_open(self, owner: User, invitation_id: int) -> Invitation:
        for invitation in await self.list_open(owner):
            if invitation.id == invitation_id:
                return invitation
        raise InvitationNotFoundError

    async def cancel(self, owner: User, invitation_id: int) -> None:
        """Raise if somebody has already joined with it."""
        self._check_owner(owner)
        async with self._uow:
            cancelled = await self._invitations.delete_unused(owner.id, invitation_id)
        if not cancelled:
            raise InvitationNotFoundError

    async def _create(self, user_id: int | None) -> Invitation:
        invitation = Invitation(
            user_id=user_id,
            # Letters, digits, _ and -: all that a t.me link can carry.
            code=secrets.token_urlsafe(16),
            expires_at=datetime.now(UTC) + LIFETIME,
        )
        async with self._uow:
            await self._invitations.add(invitation)
        return invitation

    @staticmethod
    def _check_owner(user: User) -> None:
        if not user.is_owner:
            raise OwnerOnlyError
