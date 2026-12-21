from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hroshyky.domains.users.enums import IdentityProvider, Language
from hroshyky.domains.users.models import User, UserIdentity


class UsersRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_identity(self, provider: IdentityProvider, external_id: str) -> User | None:
        user: User | None = await self._session.scalar(
            select(User)
            .join(UserIdentity, UserIdentity.user_id == User.id)
            .where(UserIdentity.provider == provider, UserIdentity.external_id == external_id)
        )
        return user

    async def create(
        self, provider: IdentityProvider, external_id: str, language: Language
    ) -> User:
        """Raise `IntegrityError` if the login already belongs to an account."""
        user = User(language=language)
        self._session.add(user)
        await self._session.flush()
        self._session.add(UserIdentity(user_id=user.id, provider=provider, external_id=external_id))
        await self._session.flush()
        return user
