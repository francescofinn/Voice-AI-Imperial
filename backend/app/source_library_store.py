"""Column-limited source reads through Supabase PostgreSQL."""
from contextlib import contextmanager
from typing import Annotated, Literal, Protocol
from urllib.parse import quote, urldefrag
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel, Field, SecretStr, ValidationError


class SourceEdition(BaseModel):
    source_id: UUID
    version_id: UUID
    title: str
    canonical_url: str
    academic_year: str | None
    scope: str | None
    edition: str | None
    is_current: bool


class SourcePage(BaseModel):
    items: list[SourceEdition]
    next_cursor: str | None


class PdfLocator(BaseModel):
    kind: Literal["pdf"] = "pdf"
    page_label: str
    viewer_page: int = Field(ge=1)


class HtmlLocator(BaseModel):
    kind: Literal["html"] = "html"
    heading: str
    url: str


class SourceChunk(BaseModel):
    version_id: UUID
    chunk_id: UUID
    excerpt: str
    section: str | None
    locator: Annotated[PdfLocator | HtmlLocator, Field(discriminator="kind")]


class SourceStoreUnavailable(Exception):
    """The restricted reader could not complete a query."""


class SourceReadAdapter(Protocol):
    def list_editions(self, after: UUID | None, count: int) -> list[SourceEdition]: ...
    def get_edition(self, version_id: UUID) -> SourceEdition | None: ...
    def get_chunk(self, version_id: UUID, chunk_id: UUID) -> SourceChunk | None: ...


_EDITION_SELECT = """
    SELECT s.id AS source_id, v.id AS version_id, s.title, s.canonical_url,
           v.academic_year, s.scope, v.edition, v.is_current
    FROM public.source_versions v JOIN public.sources s ON s.id = v.source_id
"""


class SupabaseSourceReader:
    def __init__(self, dsn: SecretStr | None):
        self.dsn = dsn

    @contextmanager
    def _connection(self):
        """Use the dedicated library login and let RLS enforce publication."""
        if self.dsn is None:
            raise SourceStoreUnavailable()
        try:
            with psycopg.connect(self.dsn.get_secret_value(), row_factory=dict_row, connect_timeout=4) as conn:
                conn.read_only = True
                conn.execute("SET LOCAL ROLE policy_desk_library_reader")
                conn.execute("SET LOCAL statement_timeout = '3s'")
                yield conn
        except (psycopg.Error, ValidationError):
            raise SourceStoreUnavailable() from None

    def list_editions(self, after: UUID | None, count: int) -> list[SourceEdition]:
        with self._connection() as conn:
            rows = conn.execute(
                _EDITION_SELECT + """
                WHERE v.is_current AND (%s::uuid IS NULL OR v.id > %s)
                ORDER BY v.id LIMIT %s
                """, (after, after, count),
            ).fetchall()
            return [SourceEdition.model_validate(row) for row in rows]

    def get_edition(self, version_id: UUID) -> SourceEdition | None:
        with self._connection() as conn:
            row = conn.execute(_EDITION_SELECT + " WHERE v.id = %s", (version_id,)).fetchone()
            return SourceEdition.model_validate(row) if row else None

    def get_chunk(self, version_id: UUID, chunk_id: UUID) -> SourceChunk | None:
        with self._connection() as conn:
            row = conn.execute("""
                SELECT c.version_id, c.id AS chunk_id, c.content AS excerpt, c.heading AS section,
                       c.page_label, c.page_index, c.html_anchor, v.media_type, s.canonical_url
                FROM public.chunks c
                JOIN public.source_versions v ON v.id = c.version_id
                JOIN public.sources s ON s.id = v.source_id
                WHERE c.version_id = %s AND c.id = %s
                  AND ((v.media_type = 'application/pdf' AND c.page_index >= 1
                        AND nullif(btrim(c.page_label), '') IS NOT NULL)
                    OR (v.media_type = 'text/html' AND nullif(btrim(c.heading), '') IS NOT NULL))
                """, (version_id, chunk_id)).fetchone()
            if row is None:
                return None
            if row["media_type"] == "application/pdf":
                locator = PdfLocator(page_label=row["page_label"], viewer_page=row["page_index"])
            else:
                url = urldefrag(row["canonical_url"]).url
                if row["html_anchor"]:
                    url += "#" + quote(row["html_anchor"], safe="%")
                locator = HtmlLocator(heading=row["section"], url=url)
            return SourceChunk(**row, locator=locator)
