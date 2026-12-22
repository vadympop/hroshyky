import datetime
from decimal import Decimal

from hroshyky.core.database.uow import UoW
from hroshyky.domains.categories.exceptions import CategoryNotFoundError
from hroshyky.domains.categories.models import Category
from hroshyky.domains.categories.repository import CategoriesRepository
from hroshyky.domains.transactions.consts import FIRST_YEAR, NOTE_MAX_LENGTH, TIMEZONE
from hroshyky.domains.transactions.enums import TransactionType
from hroshyky.domains.transactions.exceptions import (
    DifferentCurrencyError,
    InvalidAmountError,
    InvalidDateError,
    InvalidNoteError,
    SameWalletError,
    SplitAmountError,
    TransactionNotFoundError,
)
from hroshyky.domains.transactions.models import Transaction, TransactionEntry
from hroshyky.domains.transactions.repository import TransactionsRepository
from hroshyky.domains.wallets.enums import Currency
from hroshyky.domains.wallets.exceptions import WalletArchivedError, WalletNotFoundError
from hroshyky.domains.wallets.models import Wallet
from hroshyky.domains.wallets.repository import WalletsRepository

EXPENSE, INCOME = TransactionType.EXPENSE, TransactionType.INCOME


def today() -> datetime.date:
    return datetime.datetime.now(TIMEZONE).date()


class TransactionsService:
    def __init__(
        self,
        transactions: TransactionsRepository,
        wallets: WalletsRepository,
        categories: CategoriesRepository,
        uow: UoW,
    ) -> None:
        self._transactions = transactions
        self._wallets = wallets
        self._categories = categories
        self._uow = uow

    async def get(self, user_id: int, transaction_id: int) -> Transaction:
        transaction = await self._transactions.get(user_id, transaction_id)
        if transaction is None:
            raise TransactionNotFoundError
        return transaction

    async def list_latest(self, user_id: int, limit: int, offset: int = 0) -> list[Transaction]:
        return await self._transactions.list_latest(user_id, limit, offset)

    async def default_wallet(self, user_id: int, currency: Currency | None = None) -> Wallet | None:
        """The wallet used last, or the oldest one before anything was entered."""
        last = await self._transactions.last_wallet(user_id, currency)
        if last is not None:
            return last
        for wallet in await self._wallets.get_many(user_id):
            if not wallet.is_archived and currency in (None, wallet.currency):
                return wallet
        return None

    async def add_expense(
        self, user_id: int, wallet_id: int, amount: Decimal, note: str | None = None
    ) -> Transaction:
        """Save an expense for today, in the category this note had the last time."""
        return await self._save(await self.prepare(EXPENSE, user_id, wallet_id, amount, note))

    async def add_income(
        self, user_id: int, wallet_id: int, amount: Decimal, note: str | None = None
    ) -> Transaction:
        return await self._save(await self.prepare(INCOME, user_id, wallet_id, amount, note))

    async def transfer(
        self,
        user_id: int,
        source_id: int,
        target_id: int,
        amount: Decimal,
        received: Decimal | None = None,
    ) -> Transaction:
        """Move money between two wallets of the user, today.

        `received` is what arrives when the wallets have different currencies.
        """
        received = amount if received is None else received
        self._check_amount(amount)
        self._check_amount(received)
        if source_id == target_id:
            raise SameWalletError
        source = await self._active_wallet(user_id, source_id)
        target = await self._active_wallet(user_id, target_id)
        return await self._save(
            Transaction(
                user_id=user_id,
                type=TransactionType.TRANSFER,
                date=today(),
                entries=[
                    TransactionEntry(user_id=user_id, wallet=source, amount=-amount),
                    TransactionEntry(user_id=user_id, wallet=target, amount=received),
                ],
            )
        )

    async def adjust_balance(
        self, user_id: int, wallet_id: int, balance: Decimal
    ) -> Transaction | None:
        """Make the balance what the user counted. Return `None` if it already is."""
        wallet = await self._active_wallet(user_id, wallet_id)
        difference = balance - (await self._wallets.balances(user_id))[wallet.id]
        if not difference:
            return None
        return await self._save(
            Transaction(
                user_id=user_id,
                type=TransactionType.ADJUSTMENT,
                date=today(),
                entries=[TransactionEntry(user_id=user_id, wallet=wallet, amount=difference)],
            )
        )

    async def set_category(
        self, user_id: int, transaction_id: int, category_id: int
    ) -> Transaction:
        expense = await self._get_of_type(user_id, transaction_id, EXPENSE)
        category = await self._categories.get(user_id, category_id)
        if category is None:
            raise CategoryNotFoundError
        async with self._uow:
            expense.category = category
        return expense

    async def set_date(self, user_id: int, transaction_id: int, date: datetime.date) -> Transaction:
        transaction = await self.get(user_id, transaction_id)
        if date.year < FIRST_YEAR or date > today():
            raise InvalidDateError
        async with self._uow:
            transaction.date = date
            for entry in transaction.entries:
                entry.eur_rate = None  # Another day has another rate.
        return transaction

    async def set_note(self, user_id: int, transaction_id: int, note: str) -> Transaction:
        transaction = await self.get(user_id, transaction_id)
        cleaned = self._clean_note(note)
        async with self._uow:
            transaction.note = cleaned
        return transaction

    async def set_amount(self, user_id: int, transaction_id: int, amount: Decimal) -> Transaction:
        """Change the total. The first wallet pays the difference, the others keep their parts."""
        transaction = await self._get_of_type(user_id, transaction_id, EXPENSE, INCOME)
        self._check_amount(amount)
        first, *others = transaction.entries
        rest = amount - sum((abs(entry.amount) for entry in others), Decimal(0))
        if rest <= 0:
            raise SplitAmountError
        async with self._uow:
            first.amount = rest.copy_sign(first.amount)
        return transaction

    async def set_wallet(self, user_id: int, transaction_id: int, wallet_id: int) -> Transaction:
        """Take the whole amount from (or to) one wallet, which also undoes a split.

        The number stays the same, so another currency gives it another value.
        """
        transaction = await self._get_of_type(user_id, transaction_id, EXPENSE, INCOME)
        wallet = await self._active_wallet(user_id, wallet_id)
        first = transaction.entries[0]
        async with self._uow:
            first.amount = transaction.total.copy_sign(first.amount)
            if wallet.currency is not first.wallet.currency:
                first.eur_rate = None
            first.wallet = wallet
            del transaction.entries[1:]
        return transaction

    async def split(
        self, user_id: int, transaction_id: int, wallet_id: int, amount: Decimal
    ) -> Transaction:
        """Let another wallet pay a part of an expense. The total stays the same."""
        expense = await self._get_of_type(user_id, transaction_id, EXPENSE)
        self._check_amount(amount)
        wallet = await self._active_wallet(user_id, wallet_id)
        if wallet.id in {entry.wallet_id for entry in expense.entries}:
            raise SameWalletError
        if wallet.currency is not expense.currency:
            raise DifferentCurrencyError
        first = expense.entries[0]
        if amount >= -first.amount:
            raise SplitAmountError
        async with self._uow:
            first.amount += amount
            expense.entries.append(
                TransactionEntry(
                    user_id=user_id, wallet=wallet, amount=-amount, eur_rate=first.eur_rate
                )
            )
        return expense

    async def delete(self, user_id: int, transaction_id: int) -> Transaction:
        """Delete for good. The wallets get their old balances back."""
        transaction = await self.get(user_id, transaction_id)
        async with self._uow:
            await self._transactions.delete(transaction)
        return transaction

    async def prepare(
        self,
        type: TransactionType,
        user_id: int,
        wallet_id: int,
        amount: Decimal,
        note: str | None = None,
        date: datetime.date | None = None,
    ) -> Transaction:
        """An expense or an income that is not saved yet, for services that save more with it."""
        self._check_amount(amount)
        note = self._clean_note(note)
        wallet = await self._active_wallet(user_id, wallet_id)
        category = None
        if type is EXPENSE and note:
            category = await self.usual_category(user_id, note)
        signed = -amount if type is EXPENSE else amount
        return Transaction(
            user_id=user_id,
            type=type,
            date=date or today(),
            category=category,
            note=note,
            entries=[TransactionEntry(user_id=user_id, wallet=wallet, amount=signed)],
        )

    async def usual_category(self, user_id: int, note: str) -> Category | None:
        """The category that expenses with this note had the last time."""
        return await self._transactions.last_category(user_id, note)

    async def _save(self, transaction: Transaction) -> Transaction:
        async with self._uow:
            await self._transactions.add(transaction)
        return transaction

    async def _get_of_type(
        self, user_id: int, transaction_id: int, *types: TransactionType
    ) -> Transaction:
        transaction = await self.get(user_id, transaction_id)
        if transaction.type not in types:
            raise TransactionNotFoundError
        return transaction

    async def _active_wallet(self, user_id: int, wallet_id: int) -> Wallet:
        wallet = await self._wallets.get(user_id, wallet_id)
        if wallet is None:
            raise WalletNotFoundError
        if wallet.is_archived:
            raise WalletArchivedError
        return wallet

    @staticmethod
    def _check_amount(amount: Decimal) -> None:
        if amount <= 0:
            raise InvalidAmountError

    @staticmethod
    def _clean_note(note: str | None) -> str | None:
        note = " ".join((note or "").split())
        if len(note) > NOTE_MAX_LENGTH:
            raise InvalidNoteError
        return note or None
