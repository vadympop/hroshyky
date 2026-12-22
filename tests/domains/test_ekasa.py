from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

import pytest
from aiohttp import ClientTimeout, web
from aiohttp.test_utils import TestServer

from hroshyky.domains.bills import ekasa as module
from hroshyky.domains.bills.ekasa import Ekasa, EkasaUnavailableError
from hroshyky.domains.bills.receipt import ReceiptCode
from tests.receipts import RECEIPT_ID, payload

type Answer = Callable[[web.Request], Awaitable[web.StreamResponse]]

CODE = ReceiptCode(RECEIPT_ID, {"receiptId": RECEIPT_ID})
# The fixture `ekasa` replaces the method, and this file tests the real one.
find = Ekasa.find


@pytest.fixture
async def answer_with(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Callable[[Answer], Any]]:
    """Starts a server with the given handler in place of eKasa."""
    servers: list[TestServer] = []

    async def start(handler: Answer) -> None:
        app = web.Application()
        app.router.add_post("/find", handler)
        servers.append(TestServer(app))
        await servers[-1].start_server()
        monkeypatch.setattr(module, "EKASA_URL", str(servers[-1].make_url("/find")))

    yield start
    for server in servers:
        await server.close()


async def test_known_receipt(answer_with: Callable[[Answer], Any]) -> None:
    questions = []

    async def answer(request: web.Request) -> web.Response:
        questions.append(await request.json())
        return web.json_response({"returnValue": 0, "receipt": payload()})

    await answer_with(answer)

    assert await find(Ekasa(), CODE) == payload()
    assert questions == [{"receiptId": RECEIPT_ID}]


async def test_unknown_receipt(answer_with: Callable[[Answer], Any]) -> None:
    async def answer(_: web.Request) -> web.Response:
        return web.json_response({"returnValue": 0, "receipt": None})

    await answer_with(answer)

    assert await find(Ekasa(), CODE) is None


@pytest.mark.parametrize(
    "response",
    [
        lambda: web.Response(status=429),
        lambda: web.Response(text="<html>Maintenance</html>", content_type="text/html"),
        lambda: web.Response(text="{", content_type="application/json"),
        lambda: web.json_response({"error": "blocked"}),
        lambda: web.json_response([]),
    ],
)
async def test_answer_without_sense(
    answer_with: Callable[[Answer], Any], response: Callable[[], web.Response]
) -> None:
    async def answer(_: web.Request) -> web.Response:
        return response()

    await answer_with(answer)

    with pytest.raises(EkasaUnavailableError):
        await find(Ekasa(), CODE)


async def test_no_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "EKASA_URL", "http://127.0.0.1:1/find")
    monkeypatch.setattr(module, "EKASA_TIMEOUT", ClientTimeout(total=1))

    with pytest.raises(EkasaUnavailableError):
        await find(Ekasa(), CODE)
