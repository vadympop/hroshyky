"""Every model in one place, so that Alembic and SQLAlchemy know all the tables."""

from hroshyky.domains.categories.models import Category
from hroshyky.domains.users.models import User, UserIdentity
from hroshyky.domains.wallets.models import Wallet

__all__ = ["Category", "User", "UserIdentity", "Wallet"]
