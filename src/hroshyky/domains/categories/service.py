from hroshyky.domains.categories.models import Category
from hroshyky.domains.categories.repository import CategoriesRepository


class CategoriesService:
    def __init__(self, categories: CategoriesRepository) -> None:
        self._categories = categories

    async def get_tree(self, user_id: int) -> list[tuple[Category, list[Category]]]:
        """Top-level categories with their children, oldest first."""
        categories = await self._categories.list_for_user(user_id)
        return [
            (parent, [child for child in categories if child.parent_id == parent.id])
            for parent in categories
            if parent.parent_id is None
        ]
