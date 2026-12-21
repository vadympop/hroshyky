from types import TracebackType
from typing import Self

from sqlalchemy.ext.asyncio import AsyncSession


class UoW:
    """One change to the database: commit when the block ends, roll back when it raises.

    Repositories never commit, so a service decides what belongs together.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if exc_type is None:
            await self._session.commit()
        else:
            await self._session.rollback()

    async def flush(self) -> None:
        """Send pending changes now, so a broken constraint raises inside the block."""
        await self._session.flush()
