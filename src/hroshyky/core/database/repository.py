"""What repositories have in common. They only query and flush; services commit."""

from collections.abc import Iterable
from typing import Any

from sqlalchemy import ColumnElement, Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from hroshyky.core.database.base_model import Base, UserOwned


class BaseRepository[ModelT: Base]:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, item: ModelT) -> None:
        await self.add_many([item])

    async def add_many(self, items: Iterable[ModelT]) -> None:
        self._session.add_all(items)
        await self._session.flush()

    async def delete(self, item: ModelT) -> None:
        await self._session.delete(item)
        await self._session.flush()

    async def _all(self, query: Select[ModelT]) -> list[ModelT]:
        return list(await self._session.scalars(query))


class UserOwnedRepository[ModelT: UserOwned](BaseRepository[ModelT]):
    """Reads the rows of one user. `user_id` is required, so no query can forget it."""

    model: type[ModelT]

    async def get(self, user_id: int, item_id: int) -> ModelT | None:
        found = await self.get_many(user_id, self.model.id == item_id)
        return found[0] if found else None

    async def get_many(
        self,
        user_id: int,
        *conditions: ColumnElement[bool],
        order_by: Iterable[ColumnElement[Any]] | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[ModelT]:
        """Oldest first, unless `order_by` says otherwise."""
        return await self._all(
            select(self.model)
            .where(self.model.user_id == user_id, *conditions)
            .order_by(*([self.model.id] if order_by is None else order_by))
            .limit(limit)
            .offset(offset)
        )
