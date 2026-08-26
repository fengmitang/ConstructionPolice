from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from construction_police import __version__
from construction_police.api.router import router
from construction_police.core.config import Settings, get_settings
from construction_police.core.exceptions import register_exception_handlers
from construction_police.core.logging import configure_logging
from construction_police.core.middleware import TraceIdMiddleware


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        configure_logging(resolved_settings.log_level)
        yield

    application = FastAPI(
        title=resolved_settings.app_name,
        version=__version__,
        debug=resolved_settings.debug,
        lifespan=lifespan,
    )
    application.add_middleware(TraceIdMiddleware)
    register_exception_handlers(application)
    application.include_router(router)
    return application


app = create_app()
