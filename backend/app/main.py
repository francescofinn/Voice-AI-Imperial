from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .admin_sources import router as admin_sources_router
from .answer_models import AnswerRequest
from .answer_store import CorpusUnavailableError, read_locations
from .config import Settings
from .policy_answers import PolicyAnswer, answer_question
from .source_library import router as source_library_router
from .source_library_store import SourceReadAdapter, SupabaseSourceReader
from .transcription_routes import router as transcription_router


class Liveness(BaseModel):
    status: Literal["ok"] = "ok"


class Readiness(BaseModel):
    status: Literal["ready"] = "ready"


class CorpusUnavailable(BaseModel):
    code: Literal["corpus_unavailable"] = "corpus_unavailable"
    message: str = "The verified policy locations are currently unavailable."


def create_app(
    settings: Settings | None = None, *, source_reader: SourceReadAdapter | None = None,
) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(title="Policy Desk API", version="0.1.0")
    app.state.settings = settings
    app.state.source_reader = (
        source_reader if source_reader is not None else SupabaseSourceReader(settings.source_library_database_url)
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Content-Type", "Authorization", "Idempotency-Key"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # Operator bodies and headers may contain confidential registration details.
        if request.url.path.startswith("/v1/admin/"):
            errors = [
                {"loc": error["loc"], "type": error["type"], "msg": error["msg"]}
                for error in exc.errors()
            ]
            return JSONResponse(status_code=422, content={"detail": errors})
        return await request_validation_exception_handler(request, exc)

    @app.get("/health/live", tags=["Health"])
    def live() -> Liveness:
        """Check that the HTTP process can respond."""
        return Liveness()

    @app.exception_handler(CorpusUnavailableError)
    async def unavailable(request: Request, exc: CorpusUnavailableError) -> JSONResponse:
        return JSONResponse(status_code=503, content=CorpusUnavailable().model_dump())

    unavailable_response = {503: {"model": CorpusUnavailable}}

    @app.get("/health/ready", tags=["Health"], responses=unavailable_response)
    def ready() -> Readiness:
        """Ready when the configured reader can retrieve a verified policy location."""
        read_locations(settings.answer_database_url)
        return Readiness()

    @app.post("/v1/answers", tags=["Answers"], responses=unavailable_response)
    def answer(request: AnswerRequest) -> PolicyAnswer:
        """Locate a supported policy section for a typed question."""
        return answer_question(request, read_locations(settings.answer_database_url))

    app.include_router(admin_sources_router)
    app.include_router(source_library_router)
    app.include_router(transcription_router)
    return app


app = create_app()
