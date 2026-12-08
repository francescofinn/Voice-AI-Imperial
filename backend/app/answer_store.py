"""Load the small, reviewed set of citation locations for the first pilot."""
import psycopg
from psycopg.rows import dict_row
from pydantic import SecretStr, ValidationError

from .policy_answers import Location


class CorpusUnavailableError(Exception):
    """No verified locations available or database unavailable."""


def read_locations(dsn: SecretStr | None) -> list[Location]:
    if not dsn:
        raise CorpusUnavailableError()
    try:
        with psycopg.connect(dsn.get_secret_value(), row_factory=dict_row, connect_timeout=4) as conn:
            conn.read_only = True
            conn.execute("SET LOCAL statement_timeout = '3s'")
            rows = conn.execute("""
                SELECT topic, programme, entry_cohort, source_id, version_id, chunk_id,
                       title, academic_year, section, page_label, viewer_page,
                       canonical_url, content_sha256
                FROM policy_answer_api.verified_locations
                ORDER BY topic, version_id, chunk_id
            """).fetchall()
            if not rows:
                raise CorpusUnavailableError()
            return [Location.model_validate(row) for row in rows]
    except (psycopg.Error, ValidationError):
        raise CorpusUnavailableError() from None
