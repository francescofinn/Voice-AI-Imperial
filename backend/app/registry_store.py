"""PostgreSQL persistence for operator source registration."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from uuid import UUID

import psycopg
from psycopg import IsolationLevel, sql
from psycopg.errors import CheckViolation, UniqueViolation
from psycopg.types.json import Jsonb


class SourceNotFound(Exception):
    pass


class SourceConflict(Exception):
    pass


class InvalidSourceDates(Exception):
    pass


class RegistryUnavailable(Exception):
    pass


_EDITABLE_FIELDS = {
    "canonical_url", "title", "publisher", "scope", "permitted_uses",
    "effective_from", "effective_until", "collection_enabled",
}


@contextmanager
def _registry_cursor(dsn: str) -> Iterator[psycopg.Cursor]:
    try:
        with psycopg.connect(dsn, connect_timeout=3) as connection:
            connection.isolation_level = IsolationLevel.READ_COMMITTED
            with connection.cursor() as cursor:
                cursor.execute("SET LOCAL statement_timeout = '5s'")
                cursor.execute("SET LOCAL lock_timeout = '3s'")
                yield cursor
    except UniqueViolation:
        raise SourceConflict() from None
    except CheckViolation as error:
        if error.diag.constraint_name == "source_effective_date_order":
            raise InvalidSourceDates() from None
        raise RegistryUnavailable() from None
    except psycopg.Error:
        raise RegistryUnavailable() from None


def create_source(dsn: str, key: UUID, data: dict) -> UUID:
    # The API supplies validated fields. Materialise defaults so an omitted
    # optional field and its explicit default have the same replay identity.
    payload = {"effective_from": None, "effective_until": None, "collection_enabled": True, **data}
    for field in ("effective_from", "effective_until"):
        if isinstance(payload[field], date):
            payload[field] = payload[field].isoformat()

    with _registry_cursor(dsn) as cursor:
        cursor.execute(
            """
            INSERT INTO policy_desk_private.sources (
                registration_key, registration_payload, canonical_url, title, publisher,
                scope, permitted_uses, effective_from, effective_until, collection_enabled
            ) VALUES (
                %(key)s, %(payload)s, %(canonical_url)s, %(title)s, %(publisher)s,
                %(scope)s, %(permitted_uses)s, %(effective_from)s, %(effective_until)s,
                %(collection_enabled)s
            )
            ON CONFLICT DO NOTHING
            RETURNING source_id
            """,
            {**payload, "key": key, "payload": Jsonb(payload)},
        )
        created = cursor.fetchone()
        if created:
            return created[0]

        # A concurrent insert may have won either unique constraint. A fresh
        # READ COMMITTED statement can see its committed idempotency record.
        cursor.execute(
            """
            SELECT source_id FROM policy_desk_private.sources
            WHERE registration_key = %s AND registration_payload = %s
            """,
            (key, Jsonb(payload)),
        )
        original = cursor.fetchone()
        if original:
            return original[0]
        raise SourceConflict()


def update_source(dsn: str, source_id: UUID, changes: dict) -> UUID:
    if not changes or not changes.keys() <= _EDITABLE_FIELDS:
        raise ValueError("A patch must contain editable source fields.")
    assignments = [
        sql.SQL("{} = %s").format(sql.Identifier(field))
        for field in changes
    ]
    statement = sql.SQL(
        "UPDATE policy_desk_private.sources SET {} WHERE source_id = %s RETURNING source_id"
    ).format(sql.SQL(", ").join(assignments))
    with _registry_cursor(dsn) as cursor:
        # PostgreSQL locks this row and checks the merged date window. Updating
        # only supplied columns preserves disjoint edits made by another caller.
        cursor.execute(statement, (*changes.values(), source_id))
        updated = cursor.fetchone()
        if updated:
            return updated[0]
        raise SourceNotFound()
