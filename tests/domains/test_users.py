import asyncio

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hroshyky.domains.categories.enums import DEFAULT_TREE
from hroshyky.domains.services import Services
from hroshyky.domains.users.enums import Language


@pytest.mark.parametrize(
    ("code", "expected"),
    [("uk", "uk"), ("uk-UA", "uk"), ("en", "en"), ("sk", "en"), ("", "en"), (None, "en")],
)
def test_language_from_code(code: str | None, expected: str) -> None:
    assert Language.from_code(code) == expected


async def test_registration_creates_an_account_with_default_categories(services: Services) -> None:
    assert await services.users.get_by_telegram_id(42) is None

    user = await services.users.register_telegram(42, Language.UK)

    found = await services.users.get_by_telegram_id(42)
    assert found is not None
    assert (found.id, found.language) == (user.id, Language.UK)
    tree = await services.categories.get_tree(user.id)
    assert {p.code: tuple(c.code for c in children) for p, children in tree} == DEFAULT_TREE


async def test_simultaneous_registrations_share_one_account(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def register() -> int:
        async with session_factory() as session:
            user = await Services.from_session(session).users.register_telegram(42, Language.EN)
            return user.id

    ids = await asyncio.gather(*(register() for _ in range(5)))

    assert len(set(ids)) == 1
    async with session_factory() as session:
        tree = await Services.from_session(session).categories.get_tree(ids[0])
    assert len(tree) == len(DEFAULT_TREE)


async def test_language_change_is_saved(
    session_factory: async_sessionmaker[AsyncSession], services: Services
) -> None:
    user = await services.users.register_telegram(42, Language.EN)

    await services.users.set_language(user, Language.UK)

    async with session_factory() as session:
        reloaded = await Services.from_session(session).users.get_by_telegram_id(42)
    assert reloaded is not None
    assert reloaded.language is Language.UK
