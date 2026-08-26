import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from construction_police.core.request_context import trace_id_context

logger = logging.getLogger(__name__)


def _payload(code: str, message: str) -> dict[str, str | None]:
    return {"code": code, "message": message, "trace_id": trace_id_context.get()}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(422, content=_payload("validation_error", str(exc)))

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            exc.status_code,
            content=_payload("http_error", str(exc.detail)),
            headers=exc.headers,
        )

    @app.exception_handler(Exception)
    async def unhandled_error(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled application error", exc_info=exc)
        return JSONResponse(
            500,
            content=_payload("internal_error", "Internal server error"),
        )
