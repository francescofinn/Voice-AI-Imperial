from typing import Annotated, Literal
from uuid import UUID

from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, StringConstraints

from .config import Settings


ScopeText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)]


class AcademicScope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    programme: ScopeText | None = None
    academic_year: ScopeText | None = None
    entry_cohort: ScopeText | None = None
    study_level: ScopeText | None = None


class AnswerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    turn_id: UUID
    question: Question
    scope: AcademicScope | None = None


class Liveness(BaseModel):
    status: Literal["ok"] = "ok"


class CorpusUnavailable(BaseModel):
    code: Literal["corpus_unavailable"] = "corpus_unavailable"
    message: str = "Policy answers require a published corpus and a connected retriever."


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(title="Policy Desk API", version="0.1.0")
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @app.get("/health/live", tags=["Health"])
    def live() -> Liveness:
        """Check that the HTTP process can respond."""
        return Liveness()

    @app.get("/health/ready", tags=["Health"], status_code=status.HTTP_503_SERVICE_UNAVAILABLE)
    def ready() -> CorpusUnavailable:
        """Answer-serving readiness. The starter has no retrieval adapter."""
        return CorpusUnavailable()

    @app.post("/v1/answers", tags=["Answers"], status_code=status.HTTP_503_SERVICE_UNAVAILABLE)
    def answer(request: AnswerRequest) -> CorpusUnavailable:
        """Validate one typed turn. Retrieval will be connected in a later milestone."""
        return CorpusUnavailable()

    return app


app = create_app()
