from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError

from hroshyky.core.database.uow import UoW
from hroshyky.domains.categories.repository import CategoriesRepository
from hroshyky.domains.invitations.exceptions import InvalidInvitationError
from hroshyky.domains.invitations.repository import InvitationsRepository
from hroshyky.domains.users.enums import IdentityProvider, Language
from hroshyky.domains.users.models import User
from hroshyky.domains.users.repository import UsersRepository


class UsersService:
    def __init__(
        self,
        users: UsersRepository,
        categories: CategoriesRepository,
        invitations: InvitationsRepository,
        uow: UoW,
    ) -> None:
        self._users = users
        self._categories = categories
        self._invitations = invitations
        self._uow = uow

    async def get_by_telegram_id(self, telegram_id: int) -> User | None:
        return await self._users.get_by_identity(IdentityProvider.TELEGRAM, str(telegram_id))

    async def register_telegram(self, telegram_id: int, language: Language) -> User:
        """Create an account with the default categories, or return the existing one."""
        try:
            async with self._uow:
                user = await self._users.create(
                    IdentityProvider.TELEGRAM, str(telegram_id), language
                )
                await self._categories.create_defaults(user.id)
                return user
        except IntegrityError:
            # Two quick taps on Start: the other one has just created the account.
            existing = await self.get_by_telegram_id(telegram_id)
            if existing is None:
                raise
            return existing

    async def join_with_telegram(
        self, code: str, telegram_id: int, name: str, language: Language
    ) -> User:
        """Use up an invitation to create an account, or return the existing one."""
        try:
            async with self._uow:
                invitation = await self._invitations.claim(code, datetime.now(UTC))
                if invitation is None:
                    raise InvalidInvitationError
                user = await self._users.create(
                    IdentityProvider.TELEGRAM, str(telegram_id), language
                )
                user.is_owner = invitation.makes_owner
                invitation.used_by_id = user.id
                invitation.used_by_name = name
                await self._categories.create_defaults(user.id)
                return user
        except InvalidInvitationError, IntegrityError:
            # Two quick taps on Start: the other one has just created the account.
            existing = await self.get_by_telegram_id(telegram_id)
            if existing is None:
                raise
            return existing

    async def become_owner(self, user: User, code: str) -> bool:
        """Make an existing account an owner with an invitation created on the server.

        Other invitations are left alone: they are for people without an account.
        """
        if user.is_owner:
            return False
        async with self._uow:
            invitation = await self._invitations.claim(code, datetime.now(UTC), owner_only=True)
            if invitation is None:
                return False
            invitation.used_by_id = user.id
            user.is_owner = True
            return True

    async def set_language(self, user: User, language: Language) -> None:
        async with self._uow:
            user.language = language
