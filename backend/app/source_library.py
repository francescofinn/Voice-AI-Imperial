"""Read-only HTTP endpoints for the published pilot library."""
import base64
from hmac import compare_digest
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .source_library_store import (
    SourceChunk, SourceEdition, SourcePage, SourceReadAdapter, SourceStoreUnavailable,
)


router = APIRouter(prefix="/v1/sources", tags=["Sources"])
bearer = HTTPBearer(auto_error=False)


def library_reader(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> SourceReadAdapter:
    """Authorize the pilot caller before exposing the restricted reader."""
    token = request.app.state.settings.pilot_library_token
    if token is None:
        raise HTTPException(503, "Source library unavailable")
    if credentials is None or not compare_digest(
        credentials.credentials.encode(), token.get_secret_value().encode()
    ):
        raise HTTPException(401, "Pilot access required", headers={"WWW-Authenticate": "Bearer"})
    return request.app.state.source_reader


Reader = Annotated[SourceReadAdapter, Depends(library_reader)]


def encode_cursor(version_id: UUID) -> str:
    return base64.urlsafe_b64encode(version_id.bytes).decode().rstrip("=")


def decode_cursor(cursor: str) -> UUID:
    """Accept only canonical tokens produced by this API."""
    try:
        version_id = UUID(bytes=base64.b64decode(cursor + "==", altchars=b"-_", validate=True))
        if encode_cursor(version_id) == cursor:
            return version_id
    except ValueError:
        pass
    raise HTTPException(422, "Invalid source cursor")


@router.get("", responses={503: {"description": "Source library unavailable"}})
def list_sources(
    reader: Reader,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query(min_length=22, max_length=22)] = None,
) -> SourcePage:
    """Read one extra row to determine whether a continuation exists."""
    after = decode_cursor(cursor) if cursor is not None else None
    try:
        rows = reader.list_editions(after, limit + 1)
    except SourceStoreUnavailable:
        raise HTTPException(503, "Source library unavailable") from None
    items = rows[:limit]
    next_cursor = encode_cursor(items[-1].version_id) if len(rows) > limit else None
    return SourcePage(items=items, next_cursor=next_cursor)


@router.get("/{version_id}")
def get_source(version_id: UUID, reader: Reader) -> SourceEdition:
    """Resolve the exact edition, including eligible superseded editions."""
    try:
        edition = reader.get_edition(version_id)
    except SourceStoreUnavailable:
        raise HTTPException(503, "Source library unavailable") from None
    if edition is None:
        raise HTTPException(404, "Source edition not found")
    return edition


@router.get("/{version_id}/chunks/{chunk_id}")
def get_source_chunk(version_id: UUID, chunk_id: UUID, reader: Reader) -> SourceChunk:
    """Resolve a passage only within the requested edition."""
    try:
        chunk = reader.get_chunk(version_id, chunk_id)
    except SourceStoreUnavailable:
        raise HTTPException(503, "Source library unavailable") from None
    if chunk is None:
        raise HTTPException(404, "Source passage not found")
    return chunk
