"""Every model in one place, so that Alembic and SQLAlchemy know all the tables."""

from hroshyky.domains.categories.models import Category
from hroshyky.domains.users.models import User, UserIdentity

__all__ = ["Category", "User", "UserIdentity"]
