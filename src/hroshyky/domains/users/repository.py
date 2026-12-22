from sqlalchemy import select

from hroshyky.core.database.repository import BaseRepository
from hroshyky.domains.users.enums import IdentityProvider, Language
from hroshyky.domains.users.models import User, UserIdentity


class UsersRepository(BaseRepository[User]):
    async def get_by_identity(self, provider: IdentityProvider, external_id: str) -> User | None:
        user: User | None = await self._session.scalar(
            select(User)
            .join(UserIdentity, UserIdentity.user_id == User.id)
            .where(UserIdentity.provider == provider, UserIdentity.external_id == external_id)
        )
        return user

    async def get(self, user_id: int) -> User | None:
        return await self._session.get(User, user_id)

    async def get_external_id(self, user_id: int, provider: IdentityProvider) -> str | None:
        external_id: str | None = await self._session.scalar(
            select(UserIdentity.external_id).where(
                UserIdentity.user_id == user_id, UserIdentity.provider == provider
            )
        )
        return external_id

    async def create(
        self, provider: IdentityProvider, external_id: str, language: Language
    ) -> User:
        """Raise `IntegrityError` if the login already belongs to an account."""
        user = User(language=language)
        await self.add(user)
        self._session.add(UserIdentity(user_id=user.id, provider=provider, external_id=external_id))
        await self._session.flush()
        return user
