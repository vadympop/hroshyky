import asyncio
import os
import signal

import pytest

from hroshyky.core.shutdown import stop_on_signal


async def test_signal_sets_the_event() -> None:
    stop = stop_on_signal()

    os.kill(os.getpid(), signal.SIGTERM)

    async with asyncio.timeout(1):
        await stop.wait()


async def test_works_where_signal_handlers_are_not_supported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unsupported(*_: object) -> None:
        raise NotImplementedError

    monkeypatch.setattr(asyncio.get_running_loop(), "add_signal_handler", unsupported)

    assert not stop_on_signal().is_set()
