from collections import defaultdict
from collections.abc import Mapping
from dataclasses import replace
from decimal import ROUND_HALF_UP, Decimal

from hroshyky.core.consts import CENT
from hroshyky.core.database.uow import UoW
from hroshyky.domains.bills.consts import NAME_MAX_LENGTH
from hroshyky.domains.bills.enums import BillSource, Unit
from hroshyky.domains.bills.models import Bill, BillItem
from hroshyky.domains.categories.consts import DEFAULT_TREE
from hroshyky.domains.categories.enums import DefaultCategory
from hroshyky.domains.categories.models import Category
from hroshyky.domains.categories.repository import CategoriesRepository
from hroshyky.domains.imports.exceptions import NoExchangeRateError
from hroshyky.domains.imports.models import ImportedRow
from hroshyky.domains.imports.repository import ImportsRepository
from hroshyky.domains.imports.workbook import Expense, Month, Purchase, Workbook
from hroshyky.domains.transactions.consts import NOTE_MAX_LENGTH
from hroshyky.domains.transactions.enums import TransactionType
from hroshyky.domains.transactions.models import Transaction, TransactionEntry
from hroshyky.domains.wallets.enums import Currency
from hroshyky.domains.wallets.exceptions import WalletArchivedError, WalletNotFoundError
from hroshyky.domains.wallets.models import Wallet
from hroshyky.domains.wallets.repository import WalletsRepository

_PARENTS = {
    category: parent
    for parent, children in DEFAULT_TREE.items()
    for category in (parent, *children)
}


class ImportsService:
    """Saves what `read_workbook` has found.

    The user has already told the bot how much is in each wallet now, and the imported expenses are
    older than that. So neither an import nor its removal changes a balance: the opening balance
    moves instead.
    """

    def __init__(
        self,
        imports: ImportsRepository,
        wallets: WalletsRepository,
        categories: CategoriesRepository,
        uow: UoW,
    ) -> None:
        self._imports = imports
        self._wallets = wallets
        self._categories = categories
        self._uow = uow

    async def is_started(self, user_id: int) -> bool:
        return bool(await self._imports.keys(user_id))

    async def without_imported(self, user_id: int, book: Workbook) -> Workbook:
        """The same file with only the rows that were not imported yet."""
        known = await self._imports.keys(user_id)
        months = (
            replace(
                month,
                purchases=tuple(p for p in month.purchases if p.key not in known),
                expenses=tuple(e for e in month.expenses if e.key not in known),
            )
            for month in book.months
        )
        return replace(book, months=tuple(month for month in months if month.records))

    async def run(self, user_id: int, book: Workbook, wallet_ids: Mapping[str | None, int]) -> int:
        """Import the rows that were not imported yet, and return how many there were.

        `wallet_ids` has a wallet for each name in the file, and for `None`: rows without a name.
        """
        new = await self.without_imported(user_id, book)
        wallets = {
            name: await self._active_wallet(user_id, wallet_id)
            for name, wallet_id in wallet_ids.items()
        }
        categories = {
            category.code: category
            for category in await self._categories.get_many(user_id)
            if category.code
        }
        rows = []
        spent: defaultdict[Wallet, Decimal] = defaultdict(Decimal)
        for month in new.months:
            for record in month.records:
                if record.wallet not in wallets:
                    raise WalletNotFoundError
                wallet = wallets[record.wallet]
                amount = _amount_in(wallet.currency, record, month, book)
                spent[wallet] += amount
                transaction = _transaction(user_id, record, wallet, amount, categories)
                rows.append(ImportedRow(user_id=user_id, key=record.key, transaction=transaction))
        async with self._uow:
            for wallet, total in spent.items():
                wallet.opening_balance += total
            await self._imports.add_many(rows)
        return len(rows)

    async def undo(self, user_id: int) -> int:
        """Delete everything that was ever imported, and return how many transactions there were."""
        async with self._uow:
            for wallet_id, total in (await self._imports.totals(user_id)).items():
                wallet = await self._wallets.get(user_id, wallet_id)
                if wallet:
                    wallet.opening_balance += total
            return await self._imports.delete_all(user_id)

    async def _active_wallet(self, user_id: int, wallet_id: int) -> Wallet:
        wallet = await self._wallets.get(user_id, wallet_id)
        if wallet is None:
            raise WalletNotFoundError
        if wallet.is_archived:
            raise WalletArchivedError
        return wallet


def _amount_in(
    currency: Currency, record: Purchase | Expense, month: Month, book: Workbook
) -> Decimal:
    """The file is in euros. In hryvnias it is what the file says, or else its rate decides."""
    if currency is Currency.EUR:
        return record.amount
    if isinstance(record, Expense) and record.hryvnias:
        return record.hryvnias
    # Not every sheet has a rate, so the closest month that has one helps.
    rates = [(abs(other.first_day - month.first_day), other.rate) for other in book.months]
    known = [(distance, rate) for distance, rate in rates if rate]
    if not known:
        raise NoExchangeRateError
    _, rate = min(known)
    return (record.amount * rate).quantize(CENT, ROUND_HALF_UP)


def _transaction(
    user_id: int,
    record: Purchase | Expense,
    wallet: Wallet,
    amount: Decimal,
    categories: Mapping[DefaultCategory, Category],
) -> Transaction:
    if isinstance(record, Expense):
        note, category = record.note, record.category
    else:
        note, category = record.shop, _main_category(record)
    return Transaction(
        user_id=user_id,
        type=TransactionType.EXPENSE,
        date=record.date,
        note=note[:NOTE_MAX_LENGTH],
        category=categories.get(category) if category else None,
        entries=[
            TransactionEntry(
                user_id=user_id,
                wallet=wallet,
                amount=-amount,
                # So that the expense is worth as many euros as the file says.
                eur_rate=None if wallet.currency is Currency.EUR else amount / record.amount,
            )
        ],
        bill=_bill(user_id, record, category, categories) if isinstance(record, Purchase) else None,
    )


def _main_category(purchase: Purchase) -> DefaultCategory | None:
    """The top-level category on which most of the money went."""
    totals: defaultdict[DefaultCategory, Decimal] = defaultdict(Decimal)
    for item in purchase.items:
        if item.category:
            totals[_PARENTS[item.category]] += item.total
    return max(totals, key=lambda category: totals[category], default=None)


def _bill(
    user_id: int,
    purchase: Purchase,
    main: DefaultCategory | None,
    categories: Mapping[DefaultCategory, Category],
) -> Bill:
    return Bill(
        user_id=user_id,
        source=BillSource.EXCEL,
        shop=purchase.shop[:NAME_MAX_LENGTH],
        total=purchase.amount,
        items=[
            BillItem(
                user_id=user_id,
                name=item.name[:NAME_MAX_LENGTH],
                quantity=item.quantity,
                # The file does not say which, but only a weight has a fraction.
                unit=Unit.PIECE if item.quantity % 1 == 0 else Unit.KILOGRAM,
                total=item.total,
                category=(
                    categories.get(item.category)
                    if item.category and item.category is not main
                    else None
                ),
            )
            for item in purchase.items
        ],
    )
