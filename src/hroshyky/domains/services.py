from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

import hroshyky.domains.models  # noqa: F401  (registers every table)
from hroshyky.core.database.uow import UoW
from hroshyky.domains.bills.ekasa import Ekasa
from hroshyky.domains.bills.repository import BillsRepository, ReceiptLookupsRepository
from hroshyky.domains.bills.service import BillsService
from hroshyky.domains.categories.repository import CategoriesRepository
from hroshyky.domains.categories.service import CategoriesService
from hroshyky.domains.imports.repository import ImportsRepository
from hroshyky.domains.imports.service import ImportsService
from hroshyky.domains.invitations.repository import InvitationsRepository
from hroshyky.domains.invitations.service import InvitationsService
from hroshyky.domains.rates.nbu import Nbu
from hroshyky.domains.rates.repository import RatesRepository
from hroshyky.domains.rates.service import RatesService
from hroshyky.domains.summaries.service import SummariesService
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
    bills: BillsService
    imports: ImportsService
    rates: RatesService
    summaries: SummariesService

    @classmethod
    def from_session(cls, session: AsyncSession) -> Services:
        uow = UoW(session)
        categories = CategoriesRepository(session)
        invitations = InvitationsRepository(session)
        wallets = WalletsRepository(session)
        transactions_repository = TransactionsRepository(session)
        transactions = TransactionsService(transactions_repository, wallets, categories, uow)
        return cls(
            users=UsersService(UsersRepository(session), categories, invitations, uow),
            categories=CategoriesService(categories),
            wallets=WalletsService(wallets, uow),
            invitations=InvitationsService(invitations, uow),
            transactions=transactions,
            bills=BillsService(
                BillsRepository(session),
                ReceiptLookupsRepository(session),
                transactions,
                Ekasa(),
                uow,
            ),
            imports=ImportsService(ImportsRepository(session), wallets, categories, uow),
            rates=RatesService(RatesRepository(session), Nbu(), uow),
            summaries=SummariesService(transactions_repository, categories),
        )
