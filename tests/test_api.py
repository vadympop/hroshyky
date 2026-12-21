from httpx import ASGITransport, AsyncClient

from hroshyky.api.app import create_app
from hroshyky.core.config import Settings


async def get_health(settings: Settings) -> tuple[int, dict[str, str]]:
    transport = ASGITransport(app=create_app(settings))
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")
    return response.status_code, response.json()


async def test_health_is_ok(settings: Settings) -> None:
    assert await get_health(settings) == (200, {"status": "ok", "database": "ok"})


async def test_health_reports_a_database_outage(settings: Settings) -> None:
    unreachable = settings.model_copy(update={"db_host": "127.0.0.1", "db_port": 1})

    assert await get_health(unreachable) == (503, {"status": "error", "database": "unavailable"})
