from hroshyky.core.database.repository import UserOwnedRepository
from hroshyky.domains.categories.consts import DEFAULT_TREE
from hroshyky.domains.categories.models import Category


class CategoriesRepository(UserOwnedRepository[Category]):
    model = Category

    async def create_defaults(self, user_id: int) -> None:
        parents = [Category(user_id=user_id, code=code) for code in DEFAULT_TREE]
        await self.add_many(parents)
        await self.add_many(
            Category(user_id=user_id, parent_id=parent.id, code=code)
            for parent, children in zip(parents, DEFAULT_TREE.values(), strict=True)
            for code in children
        )
