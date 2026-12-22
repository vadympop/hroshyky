from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hroshyky.domains.categories.enums import DEFAULT_TREE
from hroshyky.domains.categories.models import Category


class CategoriesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, user_id: int, category_id: int) -> Category | None:
        category: Category | None = await self._session.scalar(
            select(Category).where(Category.user_id == user_id, Category.id == category_id)
        )
        return category

    async def list_for_user(self, user_id: int) -> list[Category]:
        result = await self._session.scalars(
            select(Category).where(Category.user_id == user_id).order_by(Category.id)
        )
        return list(result)

    async def create_defaults(self, user_id: int) -> None:
        parents = [Category(user_id=user_id, code=code) for code in DEFAULT_TREE]
        self._session.add_all(parents)
        await self._session.flush()
        for parent, children in zip(parents, DEFAULT_TREE.values(), strict=True):
            self._session.add_all(
                Category(user_id=user_id, parent_id=parent.id, code=code) for code in children
            )
        await self._session.flush()
