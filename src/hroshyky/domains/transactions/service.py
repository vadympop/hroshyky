import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from hroshyky.core.database.uow import UoW
from hroshyky.domains.transactions.enums import TransactionType
from hroshyky.domains.transactions.exceptions import (
    InvalidAmountError,
    InvalidDateError,
    InvalidNoteError,
    TransactionNotFoundError,
)
from hroshyky.domains.transactions.models import NOTE_MAX_LENGTH, Transaction, TransactionEntry
from hroshyky.domains.transactions.repository import TransactionsRepository
from hroshyky.domains.wallets.enums import Currency
from hroshyky.domains.wallets.exceptions import WalletArchivedError, WalletNotFoundError
from hroshyky.domains.wallets.models import Wallet
from hroshyky.domains.wallets.repository import WalletsRepository

# The same for everybody until users can choose their own.
TIMEZONE = ZoneInfo("Europe/Bratislava")
FIRST_YEAR = 2000


def today() -> datetime.date:
    return datetime.datetime.now(TIMEZONE).date()


class TransactionsService:
    def __init__(
        self, transactions: TransactionsRepository, wallets: WalletsRepository, uow: UoW
    ) -> None:
        self._transactions = transactions
        self._wallets = wallets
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
        for wallet in await self._wallets.list_for_user(user_id):
            if not wallet.is_archived and currency in (None, wallet.currency):
                return wallet
        return None

    async def add_expense(
        self, user_id: int, wallet_id: int, amount: Decimal, note: str | None = None
    ) -> Transaction:
        """Save an expense for today, in the category this note had the last time."""
        return await self._add(TransactionType.EXPENSE, user_id, wallet_id, amount, note)

    async def add_income(
        self, user_id: int, wallet_id: int, amount: Decimal, note: str | None = None
    ) -> Transaction:
        return await self._add(TransactionType.INCOME, user_id, wallet_id, amount, note)

    async def delete(self, user_id: int, transaction_id: int) -> Transaction:
        """Delete for good. The wallets get their old balances back."""
        transaction = await self.get(user_id, transaction_id)
        async with self._uow:
            await self._transactions.delete(transaction)
        return transaction

    async def _add(
        self, type: TransactionType, user_id: int, wallet_id: int, amount: Decimal, note: str | None
    ) -> Transaction:
        self._check_amount(amount)
        note = self._clean_note(note)
        wallet = await self._active_wallet(user_id, wallet_id)
        category = None
        if type is TransactionType.EXPENSE and note:
            category = await self._transactions.last_category(user_id, note)
        signed = -amount if type is TransactionType.EXPENSE else amount
        transaction = Transaction(
            user_id=user_id,
            type=type,
            date=today(),
            category=category,
            note=note,
            entries=[TransactionEntry(user_id=user_id, wallet=wallet, amount=signed)],
        )
        async with self._uow:
            await self._transactions.add(transaction)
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
    def _check_date(date: datetime.date) -> None:
        if not date.year >= FIRST_YEAR or date > today():
            raise InvalidDateError

    @staticmethod
    def _clean_note(note: str | None) -> str | None:
        note = " ".join((note or "").split())
        if len(note) > NOTE_MAX_LENGTH:
            raise InvalidNoteError
        return note or None
