import asyncio
import json
from pathlib import Path

import httpx
import pytest

from construction_police.core.config import Settings
from construction_police.scene import (
    CVClient,
    CVConnectionError,
    CVResponseError,
    CVTimeoutError,
)

FIXTURE_PATH = Path("tests/fixtures/cv/yyh_yolo_detection_response.json")


def fixture_payload() -> dict:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def run_detection(handler: httpx.MockTransport):
    async def execute():
        async with httpx.AsyncClient(transport=handler) as http_client:
            client = CVClient(settings=Settings(_env_file=None), client=http_client)
            return await client.detect_image(
                filename="drawing.png",
                content=b"image-bytes",
                content_type="image/png",
            )

    return asyncio.run(execute())


def test_detect_image_posts_file_and_parses_real_shape_fixture() -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        content_type = request.headers["content-type"]
        assert content_type.startswith("multipart/form-data; boundary=")
        assert b'name="file"; filename="drawing.png"' in request.content
        return httpx.Response(200, json=fixture_payload())

    response = run_detection(httpx.MockTransport(respond))

    assert response.success is True
    assert response.data is not None
    assert response.data.detections[0].class_name == "大门"
    assert response.data.class_counts["基础设施"].count == 1
    assert response.data.class_counts["基础设施"].items == ["大门"]
    assert response.data.class_counts["道路"].items == ["施工道路"]
    assert response.data.detected_image is None


def test_detect_image_maps_timeout() -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    with pytest.raises(CVTimeoutError, match="60"):
        run_detection(httpx.MockTransport(timeout))


def test_detect_image_maps_connection_error() -> None:
    def connection_error(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(CVConnectionError, match="connection refused"):
        run_detection(httpx.MockTransport(connection_error))


def test_detect_image_rejects_http_and_invalid_payloads() -> None:
    with pytest.raises(CVResponseError) as http_error:
        run_detection(httpx.MockTransport(lambda _: httpx.Response(503, text="offline")))
    assert http_error.value.status_code == 503

    with pytest.raises(CVResponseError, match="invalid JSON"):
        run_detection(httpx.MockTransport(lambda _: httpx.Response(200, json={"data": {}})))
