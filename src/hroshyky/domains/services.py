from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

import hroshyky.domains.models  # noqa: F401  (registers every table)
from hroshyky.core.database.uow import UoW
from hroshyky.domains.categories.repository import CategoriesRepository
from hroshyky.domains.categories.service import CategoriesService
from hroshyky.domains.imports.repository import ImportsRepository
from hroshyky.domains.imports.service import ImportsService
from hroshyky.domains.invitations.repository import InvitationsRepository
from hroshyky.domains.invitations.service import InvitationsService
from hroshyky.domains.transactions.repository import TransactionsRepository
from hroshyky.domains.transactions.service import TransactionsService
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
    invitations: InvitationsService
    transactions: TransactionsService
    imports: ImportsService

    @classmethod
    def from_session(cls, session: AsyncSession) -> Services:
        uow = UoW(session)
        categories = CategoriesRepository(session)
        invitations = InvitationsRepository(session)
        wallets = WalletsRepository(session)
        return cls(
            users=UsersService(UsersRepository(session), categories, invitations, uow),
            categories=CategoriesService(categories),
            wallets=WalletsService(wallets, uow),
            invitations=InvitationsService(invitations, uow),
            transactions=TransactionsService(
                TransactionsRepository(session), wallets, categories, uow
            ),
            imports=ImportsService(ImportsRepository(session), wallets, categories, uow),
        )
