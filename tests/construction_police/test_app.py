import asyncio

import httpx

from construction_police.main import app


def test_health() -> None:
    async def request_health() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.get("/health", headers={"X-Trace-ID": "test-trace"})

    response = asyncio.run(request_health())

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "construction-police"}
    assert response.headers["X-Trace-ID"] == "test-trace"
