import datetime

from sqlalchemy import delete, select, update

from hroshyky.core.database.repository import BaseRepository
from hroshyky.domains.invitations.models import Invitation


class InvitationsRepository(BaseRepository[Invitation]):
    """Not `UserOwnedRepository`: a link created on the server belongs to nobody."""

    async def list_open(self, user_id: int, now: datetime.datetime) -> list[Invitation]:
        return await self._all(
            select(Invitation)
            .where(
                Invitation.user_id == user_id,
                Invitation.used_at.is_(None),
                Invitation.expires_at > now,
            )
            .order_by(Invitation.id)
        )

    async def list_used(self, user_id: int, limit: int) -> list[Invitation]:
        """Newest first."""
        return await self._all(
            select(Invitation)
            .where(Invitation.user_id == user_id, Invitation.used_at.is_not(None))
            .order_by(Invitation.used_at.desc())
            .limit(limit)
        )

    async def delete_unused(self, user_id: int, invitation_id: int) -> bool:
        deleted = await self._session.scalar(
            delete(Invitation)
            .where(
                Invitation.user_id == user_id,
                Invitation.id == invitation_id,
                Invitation.used_at.is_(None),
            )
            .returning(Invitation.id)
        )
        return deleted is not None

    async def claim(
        self, code: str, now: datetime.datetime, *, owner_only: bool = False
    ) -> Invitation | None:
        """Mark a working invitation as used, or return `None`.

        One statement, so of two people with the same link only one gets it.
        """
        query = update(Invitation).where(
            Invitation.code == code, Invitation.used_at.is_(None), Invitation.expires_at > now
        )
        if owner_only:
            query = query.where(Invitation.user_id.is_(None))
        invitation: Invitation | None = await self._session.scalar(
            query.values(used_at=now).returning(Invitation)
        )
        return invitation
