import datetime
from collections.abc import AsyncIterator, Awaitable, Callable
from decimal import Decimal
from typing import Any

import pytest
from aiohttp import ClientTimeout, web
from aiohttp.test_utils import TestServer

from hroshyky.domains.rates import nbu as module
from hroshyky.domains.rates.nbu import Nbu, NbuUnavailableError

type Answer = Callable[[web.Request], Awaitable[web.StreamResponse]]

FIRST, LAST = datetime.date(2026, 4, 1), datetime.date(2026, 4, 2)
# The fixture `nbu` replaces the method, and this file tests the real one.
find = Nbu.find


def day(date: str, rate: float, units: int = 1) -> dict[str, Any]:
    return {"exchangedate": date, "cc": "EUR", "rate": rate, "units": units}


@pytest.fixture
async def answer_with(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Callable[[Answer], Any]]:
    """Starts a server with the given handler in place of the bank."""
    servers: list[TestServer] = []

    async def start(handler: Answer) -> None:
        app = web.Application()
        app.router.add_get("/rates", handler)
        servers.append(TestServer(app))
        await servers[-1].start_server()
        monkeypatch.setattr(module, "NBU_URL", str(servers[-1].make_url("/rates")))

    yield start
    for server in servers:
        await server.close()


async def test_rates_of_a_period(answer_with: Callable[[Answer], Any]) -> None:
    questions = []

    async def answer(request: web.Request) -> web.Response:
        questions.append(request.query_string)
        return web.json_response([day("01.04.2026", 50.1234), day("02.04.2026", 5012, 100)])

    await answer_with(answer)

    assert await find(Nbu(), FIRST, LAST) == {FIRST: Decimal("50.1234"), LAST: Decimal("50.12")}
    assert questions == ["start=20260401&end=20260402&valcode=eur&sort=exchangedate&order=asc&json"]


@pytest.mark.parametrize(
    "response",
    [
        lambda: web.Response(status=503),
        lambda: web.Response(text="<html>Maintenance</html>", content_type="text/html"),
        lambda: web.json_response([{"message": "Wrong parameters format"}]),
        lambda: web.json_response({"error": 1}),
        lambda: web.json_response([day("2026-04-01", 50)]),
        lambda: web.json_response([day("01.04.2026", 50, 0)]),
        lambda: web.json_response(None),
    ],
)
async def test_answer_without_sense(
    answer_with: Callable[[Answer], Any], response: Callable[[], web.Response]
) -> None:
    async def answer(_: web.Request) -> web.Response:
        return response()

    await answer_with(answer)

    with pytest.raises(NbuUnavailableError):
        await find(Nbu(), FIRST, LAST)


async def test_no_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "NBU_URL", "http://127.0.0.1:1/rates")
    monkeypatch.setattr(module, "NBU_TIMEOUT", ClientTimeout(total=1))

    with pytest.raises(NbuUnavailableError):
        await find(Nbu(), FIRST, LAST)
