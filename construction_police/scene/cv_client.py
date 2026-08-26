from collections.abc import Mapping

import httpx
from pydantic import ValidationError

from construction_police.core.config import Settings, get_settings
from construction_police.scene.cv_models import CVResponse


class CVClientError(RuntimeError):
    """Base error raised at the upstream CV boundary."""


class CVTimeoutError(CVClientError):
    pass


class CVConnectionError(CVClientError):
    pass


class CVResponseError(CVClientError):
    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class CVClient:
    def __init__(
        self,
        settings: Settings | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._client = client

    async def detect_image(
        self,
        *,
        filename: str,
        content: bytes,
        content_type: str = "application/octet-stream",
    ) -> CVResponse:
        if not filename.strip():
            raise ValueError("filename cannot be empty")
        if not content:
            raise ValueError("image content cannot be empty")

        files = {"file": (filename, content, content_type)}
        try:
            response = await self._post(files)
        except httpx.TimeoutException as exc:
            raise CVTimeoutError(f"CAD Parser timed out after {self.settings.cad_parser_timeout}s") from exc
        except httpx.RequestError as exc:
            raise CVConnectionError(f"CAD Parser request failed: {exc}") from exc

        if response.is_error:
            raise CVResponseError(
                f"CAD Parser returned HTTP {response.status_code}: {response.text[:500]}",
                status_code=response.status_code,
            )

        try:
            parsed = CVResponse.from_payload(response.json())
        except (ValueError, ValidationError) as exc:
            raise CVResponseError("CAD Parser returned an invalid JSON response") from exc

        if not parsed.success:
            message = parsed.message or (parsed.data.message if parsed.data else None)
            raise CVResponseError(message or "CAD Parser reported an unsuccessful detection")
        return parsed

    async def _post(self, files: Mapping[str, tuple[str, bytes, str]]) -> httpx.Response:
        url = str(self.settings.cad_parser_url)
        if self._client is not None:
            return await self._client.post(url, files=files, timeout=self.settings.cad_parser_timeout)
        async with httpx.AsyncClient(timeout=self.settings.cad_parser_timeout) as client:
            return await client.post(url, files=files)
