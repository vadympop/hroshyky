import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hroshyky.domains.categories.consts import DEFAULT_TREE
from hroshyky.domains.invitations.exceptions import (
    InvalidInvitationError,
    InvitationNotFoundError,
    OwnerOnlyError,
)
from hroshyky.domains.invitations.models import Invitation
from hroshyky.domains.services import Services
from hroshyky.domains.users.enums import Language
from hroshyky.domains.users.models import User

SessionFactory = async_sessionmaker[AsyncSession]


async def join(services: Services, code: str, telegram_id: int, name: str = "Test") -> User:
    return await services.users.join_with_telegram(code, telegram_id, name, Language.EN)


async def expire_all(session_factory: SessionFactory) -> None:
    async with session_factory.begin() as session:
        await session.execute(update(Invitation).values(expires_at=datetime.now(UTC)))


@pytest.fixture
async def owner(services: Services) -> User:
    invitation = await services.invitations.create_for_owner()
    return await join(services, invitation.code, 100)


async def test_link_from_the_server_makes_an_owner(services: Services, owner: User) -> None:
    assert owner.is_owner
    # It belongs to nobody, so it is not in the owner's list.
    assert await services.invitations.list_joined(owner) == []


async def test_link_lets_one_person_in(services: Services, owner: User) -> None:
    invitation = await services.invitations.create(owner)
    assert timedelta(days=6) < invitation.expires_at - datetime.now(UTC) <= timedelta(days=7)

    guest = await join(services, invitation.code, 1, "Olena")

    assert not guest.is_owner
    assert await services.invitations.list_open(owner) == []
    joined = await services.invitations.list_joined(owner)
    assert [(i.used_by_id, i.used_by_name) for i in joined] == [(guest.id, "Olena")]
    with pytest.raises(InvalidInvitationError):
        await join(services, invitation.code, 2)
    assert await services.users.get_by_telegram_id(2) is None


async def test_only_one_of_two_simultaneous_people_joins(
    session_factory: SessionFactory, services: Services, owner: User
) -> None:
    code = (await services.invitations.create(owner)).code

    async def attempt(telegram_id: int) -> User:
        async with session_factory() as session:
            return await join(Services.from_session(session), code, telegram_id)

    results = await asyncio.gather(*(attempt(i) for i in range(1, 6)), return_exceptions=True)

    assert sum(isinstance(result, User) for result in results) == 1
    assert sum(isinstance(result, InvalidInvitationError) for result in results) == 4


async def test_simultaneous_taps_of_one_person_share_one_account(
    session_factory: SessionFactory, services: Services, owner: User
) -> None:
    codes = [(await services.invitations.create(owner)).code for _ in range(2)]

    async def attempt(code: str) -> int:
        async with session_factory() as session:
            return (await join(Services.from_session(session), code, 1)).id

    ids = await asyncio.gather(*(attempt(code) for code in codes * 2))

    assert len(set(ids)) == 1
    assert len(await services.categories.get_tree(ids[0])) == len(DEFAULT_TREE)
    # The link that was not needed still works.
    assert len(await services.invitations.list_open(owner)) == 1


async def test_cancelled_link_lets_nobody_in(services: Services, owner: User) -> None:
    invitation = await services.invitations.create(owner)

    await services.invitations.cancel(owner, invitation.id)

    assert await services.invitations.list_open(owner) == []
    with pytest.raises(InvalidInvitationError):
        await join(services, invitation.code, 1)


async def test_expired_link_lets_nobody_in(
    session_factory: SessionFactory, services: Services, owner: User
) -> None:
    invitation = await services.invitations.create(owner)
    await expire_all(session_factory)

    assert await services.invitations.list_open(owner) == []
    with pytest.raises(InvitationNotFoundError):
        await services.invitations.get_open(owner, invitation.id)
    with pytest.raises(InvalidInvitationError):
        await join(services, invitation.code, 1)


async def test_used_link_cannot_be_cancelled(services: Services, owner: User) -> None:
    invitation = await services.invitations.create(owner)
    await join(services, invitation.code, 1)

    with pytest.raises(InvitationNotFoundError):
        await services.invitations.cancel(owner, invitation.id)
    assert len(await services.invitations.list_joined(owner)) == 1


async def test_link_stays_used_when_the_account_is_deleted(
    session_factory: SessionFactory, services: Services, owner: User
) -> None:
    invitation = await services.invitations.create(owner)
    guest = await join(services, invitation.code, 1)
    async with session_factory.begin() as session:
        await session.execute(delete(User).where(User.id == guest.id))

    with pytest.raises(InvalidInvitationError):
        await join(services, invitation.code, 2)


async def test_only_owners_can_invite(services: Services, owner: User) -> None:
    invitation = await services.invitations.create(owner)
    guest = await join(services, (await services.invitations.create(owner)).code, 1)

    for attempt in (
        services.invitations.create(guest),
        services.invitations.list_open(guest),
        services.invitations.list_joined(guest),
        services.invitations.get_open(guest, invitation.id),
        services.invitations.cancel(guest, invitation.id),
    ):
        with pytest.raises(OwnerOnlyError):
            await attempt


async def test_owners_do_not_see_each_others_links(services: Services, owner: User) -> None:
    invitation = await services.invitations.create(owner)
    other = await join(services, (await services.invitations.create_for_owner()).code, 101)

    assert await services.invitations.list_open(other) == []
    with pytest.raises(InvitationNotFoundError):
        await services.invitations.cancel(other, invitation.id)


async def test_existing_account_becomes_an_owner(
    session_factory: SessionFactory, services: Services, owner: User
) -> None:
    guest = await join(services, (await services.invitations.create(owner)).code, 1)
    ordinary = await services.invitations.create(owner)
    from_server = await services.invitations.create_for_owner()

    assert not await services.users.become_owner(guest, "wrong")
    assert not await services.users.become_owner(guest, ordinary.code)
    assert await services.users.become_owner(guest, from_server.code)

    async with session_factory() as session:
        reloaded = await Services.from_session(session).users.get_by_telegram_id(1)
    assert reloaded is not None
    assert reloaded.is_owner
    # The ordinary link was not spent, the one from the server was.
    assert [i.id for i in await services.invitations.list_open(owner)] == [ordinary.id]
    with pytest.raises(InvalidInvitationError):
        await join(services, from_server.code, 2)
