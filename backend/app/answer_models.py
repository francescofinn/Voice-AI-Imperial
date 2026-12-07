from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints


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
