from sqlalchemy.exc import IntegrityError

from hroshyky.core.database.uow import UoW
from hroshyky.domains.categories.repository import CategoriesRepository
from hroshyky.domains.users.enums import IdentityProvider, Language
from hroshyky.domains.users.models import User
from hroshyky.domains.users.repository import UsersRepository


class UsersService:
    def __init__(self, users: UsersRepository, categories: CategoriesRepository, uow: UoW) -> None:
        self._users = users
        self._categories = categories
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

    async def set_language(self, user: User, language: Language) -> None:
        async with self._uow:
            user.language = language
