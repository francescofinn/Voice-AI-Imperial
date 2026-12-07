"""Operator endpoints for the policy source register."""

import secrets
from contextlib import contextmanager
from datetime import date
from typing import Annotated, Self
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import (
    AfterValidator, BaseModel, BeforeValidator, ConfigDict, HttpUrl, StrictBool,
    StringConstraints, model_validator,
)
from pydantic.json_schema import SkipJsonSchema

from . import registry_store


def check_source_url(url: HttpUrl) -> HttpUrl:
    if url.scheme != "https" or url.username or url.password or url.fragment is not None:
        raise ValueError("Use an HTTPS document URL without credentials or a page fragment.")
    return url


SourceURL = Annotated[HttpUrl, AfterValidator(check_source_url)]
Metadata = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]
UsageNote = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2048)]


def require_iso_day(value: object) -> str:
    if not isinstance(value, str) or len(value) != 10 or value[4] != "-" or value[7] != "-":
        raise ValueError("Use a calendar date in YYYY-MM-DD format.")
    return value


CalendarDay = Annotated[date, BeforeValidator(require_iso_day)]


class EffectiveDates(BaseModel):
    model_config = ConfigDict(extra="forbid")

    effective_from: CalendarDay | None = None
    effective_until: CalendarDay | None = None

    @model_validator(mode="after")
    def validate_dates(self) -> Self:
        if self.effective_from and self.effective_until and self.effective_from > self.effective_until:
            raise ValueError("effective_until precedes effective_from.")
        return self


class SourceCreate(EffectiveDates):
    canonical_url: SourceURL
    title: Metadata
    publisher: Metadata
    scope: Metadata
    permitted_uses: UsageNote
    collection_enabled: StrictBool = True


class SourcePatch(EffectiveDates):
    canonical_url: SourceURL | SkipJsonSchema[None] = None
    title: Metadata | SkipJsonSchema[None] = None
    publisher: Metadata | SkipJsonSchema[None] = None
    scope: Metadata | SkipJsonSchema[None] = None
    permitted_uses: UsageNote | SkipJsonSchema[None] = None
    collection_enabled: StrictBool | SkipJsonSchema[None] = None

    @model_validator(mode="after")
    def validate_patch(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Supply at least one field to update.")
        for field in self.model_fields_set - {"effective_from", "effective_until"}:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null.")
        return self


class SourceReference(BaseModel):
    source_id: UUID


bearer = HTTPBearer(auto_error=False, scheme_name="Registry operator")


def operator_database(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str:
    settings = request.app.state.settings
    if not settings.operator_token:
        raise HTTPException(503, "Source registry is not configured.")
    expected = settings.operator_token.get_secret_value().encode()
    if not credentials or not secrets.compare_digest(credentials.credentials.encode(), expected):
        raise HTTPException(401, "Operator credentials required.", headers={"WWW-Authenticate": "Bearer"})
    if not settings.registry_database_url:
        raise HTTPException(503, "Source registry is not configured.")
    return settings.registry_database_url.get_secret_value()


@contextmanager
def registry_errors():
    try:
        yield
    except registry_store.SourceNotFound:
        raise HTTPException(404, "Source does not exist.") from None
    except registry_store.SourceConflict:
        raise HTTPException(409, "The source URL or idempotency key conflicts with an existing registration.") from None
    except registry_store.InvalidSourceDates:
        raise HTTPException(422, "effective_until precedes effective_from.") from None
    except registry_store.RegistryUnavailable:
        raise HTTPException(503, "Source registry is unavailable.") from None


router = APIRouter(
    prefix="/v1/admin/sources",
    tags=["Source registration"],
    responses={
        401: {"description": "Operator credentials required"},
        409: {"description": "Conflicting source registration"},
        503: {"description": "Registry unavailable"},
    },
)
OperatorDatabase = Annotated[str, Depends(operator_database)]


@router.post("", status_code=201)
def register_source(
    source: SourceCreate,
    dsn: OperatorDatabase,
    idempotency_key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> SourceReference:
    """Register source metadata. Reusing a key and the same payload returns the original ID."""
    with registry_errors():
        source_id = registry_store.create_source(dsn, idempotency_key, source.model_dump(mode="json"))
    return SourceReference(source_id=source_id)


@router.patch("/{source_id}", responses={404: {"description": "Unknown source"}})
def amend_source(source_id: UUID, patch: SourcePatch, dsn: OperatorDatabase) -> SourceReference:
    """Correct supplied fields. A null date clears that bound."""
    changes = patch.model_dump(mode="json", exclude_unset=True)
    with registry_errors():
        updated_id = registry_store.update_source(dsn, source_id, changes)
    return SourceReference(source_id=updated_id)
