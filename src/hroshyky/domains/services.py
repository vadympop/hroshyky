from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

import hroshyky.domains.models  # noqa: F401  (registers every table)
from hroshyky.core.database.uow import UoW
from hroshyky.domains.categories.repository import CategoriesRepository
from hroshyky.domains.categories.service import CategoriesService
from hroshyky.domains.users.repository import UsersRepository
from hroshyky.domains.users.service import UsersService
from hroshyky.domains.wallets.repository import WalletsRepository
from hroshyky.domains.wallets.service import WalletsService


@dataclass(frozen=True, slots=True)
class Services:
    """All domain services on one database session. The bot and the API both start here."""

    users: UsersService
    categories: CategoriesService
    wallets: WalletsService

    @classmethod
    def from_session(cls, session: AsyncSession) -> Services:
        uow = UoW(session)
        categories = CategoriesRepository(session)
        return cls(
            users=UsersService(UsersRepository(session), categories, uow),
            categories=CategoriesService(categories),
            wallets=WalletsService(WalletsRepository(session), uow),
        )
