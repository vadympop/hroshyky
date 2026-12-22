import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from hroshyky.core.database.uow import UoW
from hroshyky.core.exceptions import DomainError
from hroshyky.domains.bills.ekasa import Ekasa, EkasaUnavailableError
from hroshyky.domains.bills.enums import BillSource, ScanStatus
from hroshyky.domains.bills.exceptions import (
    EmptyReceiptError,
    LookupNotFoundError,
    NoEuroWalletError,
)
from hroshyky.domains.bills.models import Bill, BillItem, ReceiptLookup
from hroshyky.domains.bills.receipt import Receipt, ReceiptCode
from hroshyky.domains.bills.repository import BillsRepository, ReceiptLookupsRepository
from hroshyky.domains.transactions.enums import TransactionType
from hroshyky.domains.transactions.models import Transaction
from hroshyky.domains.transactions.service import TransactionsService, today
from hroshyky.domains.wallets.enums import Currency

logger = logging.getLogger(__name__)

# A till has 96 hours to report a receipt, so the attempts cover a little more than that.
RETRY_DELAYS = [timedelta(hours=hours) for hours in (0.25, 1, 3, 6, 12, 24, 24, 26)]


@dataclass(frozen=True, slots=True)
class Scan:
    """What came out of a receipt code."""

    status: ScanStatus
    # Also there for a receipt that is not found yet, if its total is known.
    transaction: Transaction | None = None
    lookup: ReceiptLookup | None = None


class BillsService:
    def __init__(
        self,
        bills: BillsRepository,
        lookups: ReceiptLookupsRepository,
        transactions: TransactionsService,
        ekasa: Ekasa,
        uow: UoW,
    ) -> None:
        self._bills = bills
        self._lookups = lookups
        self._transactions = transactions
        self._ekasa = ekasa
        self._uow = uow

    async def scan(self, user_id: int, code: ReceiptCode) -> Scan:
        """Save the expense and the bill of a receipt.

        If eKasa does not return the receipt now, the worker keeps trying.
        """
        bill = await self._bills.get_by_code(user_id, code.text)
        if bill is not None:
            transaction = await self._transactions.get(user_id, bill.transaction_id)
            return Scan(ScanStatus.ALREADY_SAVED, transaction)
        lookup = await self._lookups.get_by_code(user_id, code.text)
        if lookup is None or lookup.transaction is None:
            # Without a wallet there is no need to ask eKasa.
            await self._wallet_id(user_id)

        status = ScanStatus.NOT_FOUND
        try:
            payload = await self._ekasa.find(code)
            receipt = _read(payload)
        except EkasaUnavailableError:
            payload = receipt = None
            status = ScanStatus.UNAVAILABLE
        if receipt is None:
            return await self._keep_trying(user_id, code, lookup, status)

        async with self._uow:
            if lookup is not None:
                lookup = await self._lookups.lock(user_id, lookup.id)
                bill = await self._bills.get_by_code(user_id, code.text)
            if bill is None:
                transaction = await self._save(user_id, code, receipt, payload, lookup)
                if lookup is not None:
                    await self._lookups.delete(lookup)
            else:
                # The worker has saved it a moment ago.
                transaction = await self._transactions.get(user_id, bill.transaction_id)
        return Scan(ScanStatus.SAVED, transaction)

    async def enter_total(self, user_id: int, lookup_id: int, amount: Decimal) -> Transaction:
        """Save the expense of a receipt that eKasa does not have yet. Its items come later."""
        if (await self._get_lookup(user_id, lookup_id)).transaction is not None:
            raise LookupNotFoundError
        transaction = await self._transactions.prepare(
            TransactionType.EXPENSE, user_id, await self._wallet_id(user_id), amount
        )
        async with self._uow:
            lookup = await self._lookups.lock(user_id, lookup_id)
            # The worker may have found it a moment ago.
            if lookup is None or lookup.transaction is not None:
                raise LookupNotFoundError
            lookup.transaction = transaction
        return transaction

    async def cancel_lookup(self, user_id: int, lookup_id: int) -> None:
        lookup = await self._get_lookup(user_id, lookup_id)
        async with self._uow:
            await self._lookups.delete(lookup)

    async def retry_next(self) -> bool:
        """Try one waiting receipt again, whoever it belongs to. Return `False` if none is due."""
        due = await self._lookups.next_due(datetime.now(UTC))
        if due is None:
            return False
        # Read now: the object expires if saving fails.
        user_id, lookup_id = due.user_id, due.id
        code = ReceiptCode.find(due.receipt_code)
        payload = receipt = None
        try:
            if code is not None:
                payload = await self._ekasa.find(code)
                receipt = _read(payload)
        except EkasaUnavailableError:
            pass

        if code is not None and receipt is not None:
            try:
                async with self._uow:
                    lookup = await self._lookups.lock(user_id, lookup_id)
                    # Otherwise the user was faster: scanned it again or cancelled it.
                    if lookup is not None and lookup.next_attempt_at is not None:
                        lookup.transaction = await self._save(
                            user_id, code, receipt, payload, lookup
                        )
                        lookup.next_attempt_at = None
                return True
            except DomainError as error:
                logger.warning("Could not save a receipt that was found: %r", error)

        async with self._uow:
            lookup = await self._lookups.lock(user_id, lookup_id)
            if lookup is not None and lookup.next_attempt_at is not None:
                lookup.attempts += 1
                lookup.next_attempt_at = _next_attempt(lookup.attempts)
        return True

    async def list_finished_lookups(self) -> list[ReceiptLookup]:
        """Lookups of all users that ended while the user was not looking.

        The transaction has a bill if the receipt was found.
        """
        return await self._lookups.list_finished()

    async def forget_lookup(self, lookup: ReceiptLookup) -> None:
        async with self._uow:
            await self._lookups.delete(lookup)

    async def _keep_trying(
        self, user_id: int, code: ReceiptCode, lookup: ReceiptLookup | None, status: ScanStatus
    ) -> Scan:
        if lookup is None:
            lookup = ReceiptLookup(user_id=user_id, receipt_code=code.text, transaction=None)
            if code.total is not None and code.total > 0:
                lookup.transaction = await self._transactions.prepare(
                    TransactionType.EXPENSE,
                    user_id,
                    await self._wallet_id(user_id),
                    code.total,
                    date=code.date,
                )
        async with self._uow:
            if lookup.next_attempt_at is None:
                lookup.attempts = 0
                lookup.next_attempt_at = _next_attempt(0)
            await self._lookups.add(lookup)
        return Scan(status, lookup.transaction, lookup)

    async def _save(
        self,
        user_id: int,
        code: ReceiptCode,
        receipt: Receipt,
        payload: dict[str, Any] | None,
        lookup: ReceiptLookup | None,
    ) -> Transaction:
        transaction = lookup.transaction if lookup else None
        if transaction is None:
            transaction = await self._new_transaction(user_id, receipt)
        else:
            # The user has entered the total. It stays as it is: they may have a reason.
            transaction.date = _date(receipt)
            if transaction.note is None:
                transaction.note = receipt.shop
            if transaction.category is None:
                transaction.category = await self._transactions.usual_category(
                    user_id, transaction.note
                )
        bill = Bill(
            user_id=user_id,
            transaction=transaction,
            source=BillSource.EKASA,
            shop=receipt.shop,
            total=receipt.total,
            issued_at=receipt.issued_at,
            receipt_code=code.text,
            payload=payload,
            items=_bill_items(user_id, receipt),
        )
        await self._bills.add(bill)
        return transaction

    async def _new_transaction(self, user_id: int, receipt: Receipt) -> Transaction:
        if not receipt.total:
            raise EmptyReceiptError
        # When goods are returned, the money comes back.
        type_ = TransactionType.EXPENSE if receipt.total > 0 else TransactionType.INCOME
        return await self._transactions.prepare(
            type_,
            user_id,
            await self._wallet_id(user_id),
            abs(receipt.total),
            receipt.shop,
            _date(receipt),
        )

    async def _wallet_id(self, user_id: int) -> int:
        wallet = await self._transactions.default_wallet(user_id, Currency.EUR)
        if wallet is None:
            raise NoEuroWalletError
        return wallet.id

    async def _get_lookup(self, user_id: int, lookup_id: int) -> ReceiptLookup:
        lookup = await self._lookups.get(user_id, lookup_id)
        if lookup is None:
            raise LookupNotFoundError
        return lookup


def _read(payload: dict[str, Any] | None) -> Receipt | None:
    if payload is None:
        return None
    try:
        return Receipt.from_payload(payload)
    except ValueError as error:
        # Retrying gives time to fix the parser.
        logger.exception("eKasa has changed the format of receipts")
        raise EkasaUnavailableError from error


def _bill_items(user_id: int, receipt: Receipt) -> list[BillItem]:
    return [
        BillItem(
            user_id=user_id,
            type=item.type,
            name=item.name,
            quantity=item.quantity,
            unit=item.unit,
            total=item.total,
            discount=item.discount,
            vat_rate=item.vat_rate,
        )
        for item in receipt.items
    ]


def _date(receipt: Receipt) -> date:
    # The clock of a till can be fast.
    return min(receipt.issued_at.date(), today())


def _next_attempt(attempts: int) -> datetime | None:
    if attempts >= len(RETRY_DELAYS):
        return None
    return datetime.now(UTC) + RETRY_DELAYS[attempts]
