"""Every model in one place, so that Alembic and SQLAlchemy know all the tables."""

from hroshyky.domains.bills.models import Bill, BillItem, ReceiptLookup
from hroshyky.domains.categories.models import Category
from hroshyky.domains.imports.models import ImportedRow
from hroshyky.domains.invitations.models import Invitation
from hroshyky.domains.rates.models import ExchangeRate
from hroshyky.domains.transactions.models import Transaction, TransactionEntry
from hroshyky.domains.users.models import User, UserIdentity
from hroshyky.domains.wallets.models import Wallet

__all__ = [
    "Bill",
    "BillItem",
    "Category",
    "ExchangeRate",
    "ImportedRow",
    "Invitation",
    "ReceiptLookup",
    "Transaction",
    "TransactionEntry",
    "User",
    "UserIdentity",
    "Wallet",
]
