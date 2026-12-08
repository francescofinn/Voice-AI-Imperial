import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase, skipUnless
from uuid import UUID, uuid4

import psycopg
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row

from app.registry_store import (
    InvalidSourceDates,
    RegistryUnavailable,
    SourceConflict,
    SourceNotFound,
    create_source,
    update_source,
)


ADMIN_DSN = os.getenv("POLICY_DESK_TEST_ADMIN_DSN")
REGISTRY_DSN = os.getenv("POLICY_DESK_TEST_REGISTRY_DSN")


def synthetic_source():
    return {
        "canonical_url": f"https://www.imperial.ac.uk/test-fixtures/{uuid4()}/",
        "title": "Fictional assessment policy",
        "publisher": "Example registry",
        "scope": "Synthetic undergraduate cohort",
        "permitted_uses": "Integration testing only",
        "effective_from": "2026-01-01",
        "effective_until": "2026-12-31",
        "collection_enabled": False,
    }


@skipUnless(ADMIN_DSN and REGISTRY_DSN, "requires disposable PostgreSQL admin and registrar test DSNs")
class RegistryStoreTests(TestCase):
    def stored_source(self, source_id):
        with psycopg.connect(ADMIN_DSN, row_factory=dict_row) as conn:
            return conn.execute(
                """
                SELECT canonical_url, title, publisher, scope, permitted_uses,
                       effective_from, effective_until, collection_enabled
                  FROM policy_desk_private.sources
                 WHERE source_id = %s
                """,
                (source_id,),
            ).fetchone()

    def test_runtime_login_cannot_change_identity_or_delete_rows(self):
        with psycopg.connect(REGISTRY_DSN) as conn:
            privileges = conn.execute(
                """
                SELECT pg_has_role(current_user, 'policy_desk_registrar', 'USAGE'),
                       has_column_privilege('policy_desk_private.sources', 'registration_key', 'UPDATE'),
                       has_column_privilege('policy_desk_private.sources', 'registration_payload', 'UPDATE'),
                       has_table_privilege('policy_desk_private.sources', 'DELETE'),
                       has_table_privilege('policy_desk_private.sources', 'TRUNCATE')
                """
            ).fetchone()
        self.assertEqual(privileges, (True, False, False, False, False))

    def test_create_persists_every_registration_field(self):
        data = synthetic_source()
        source_id = create_source(REGISTRY_DSN, uuid4(), data)

        self.assertIsInstance(source_id, UUID)
        self.assertEqual(
            self.stored_source(source_id),
            data | {"effective_from": date(2026, 1, 1), "effective_until": date(2026, 12, 31)},
        )

    def test_replaying_create_after_edit_preserves_the_edit(self):
        key = uuid4()
        data = synthetic_source()
        source_id = create_source(REGISTRY_DSN, key, data)
        edits = {"title": "Revised title", "collection_enabled": True, "effective_until": None}
        self.assertEqual(update_source(REGISTRY_DSN, source_id, edits), source_id)

        self.assertEqual(create_source(REGISTRY_DSN, key, data), source_id)
        self.assertEqual(
            self.stored_source(source_id),
            data | {"effective_from": date(2026, 1, 1)} | edits,
        )

    def test_concurrent_identical_requests_register_once(self):
        key = uuid4()
        data = synthetic_source()
        workers = 4
        start = Barrier(workers)

        def submit():
            start.wait(timeout=10)
            return create_source(REGISTRY_DSN, key, data)

        with ThreadPoolExecutor(max_workers=workers) as pool:
            submissions = [pool.submit(submit) for _ in range(workers)]
            source_ids = {entry.result(timeout=30) for entry in submissions}

        self.assertEqual(len(source_ids), 1)
        with psycopg.connect(ADMIN_DSN) as conn:
            rows = conn.execute(
                "SELECT source_id FROM policy_desk_private.sources WHERE registration_key = %s OR canonical_url = %s",
                (key, data["canonical_url"]),
            ).fetchall()
        self.assertEqual(rows, [(source_ids.pop(),)])

    def test_duplicate_url_and_conflicting_idempotency_key(self):
        data = synthetic_source()
        key = uuid4()
        source_id = create_source(REGISTRY_DSN, key, data)
        with self.assertRaises(SourceConflict):
            create_source(REGISTRY_DSN, uuid4(), data)
        with self.assertRaises(SourceConflict):
            create_source(REGISTRY_DSN, key, synthetic_source())
        self.assertEqual(create_source(REGISTRY_DSN, key, data), source_id)

    def test_repointing_to_an_existing_url_keeps_original_registration(self):
        first = synthetic_source()
        create_source(REGISTRY_DSN, uuid4(), first)
        second_id = create_source(REGISTRY_DSN, uuid4(), synthetic_source())
        before = self.stored_source(second_id)
        with self.assertRaises(SourceConflict):
            update_source(REGISTRY_DSN, second_id, {"canonical_url": first["canonical_url"], "title": "Edited"})
        self.assertEqual(self.stored_source(second_id), before)

    def test_invalid_partial_date_change_rolls_back_all_fields(self):
        source_id = create_source(REGISTRY_DSN, uuid4(), synthetic_source())
        before = self.stored_source(source_id)
        edits = {"effective_from": "2027-01-01", "title": "Would cross the existing end date"}
        with self.assertRaises(InvalidSourceDates):
            update_source(REGISTRY_DSN, source_id, edits)
        self.assertEqual(self.stored_source(source_id), before)

    def test_concurrent_patches_respect_the_combined_date_window(self):
        source_id = create_source(REGISTRY_DSN, uuid4(), synthetic_source())
        start = Barrier(2)

        def try_patch(changes):
            start.wait(timeout=10)
            try:
                update_source(REGISTRY_DSN, source_id, changes)
            except InvalidSourceDates:
                return False
            return True

        with ThreadPoolExecutor(max_workers=2) as pool:
            later_start = pool.submit(try_patch, {"effective_from": "2026-10-01"})
            earlier_end = pool.submit(try_patch, {"effective_until": "2026-06-30"})
            start_applied = later_start.result(timeout=30)
            end_applied = earlier_end.result(timeout=30)

        self.assertNotEqual(start_applied, end_applied)
        row = self.stored_source(source_id)
        self.assertEqual(row["effective_from"], date(2026, 10, 1) if start_applied else date(2026, 1, 1))
        self.assertEqual(row["effective_until"], date(2026, 6, 30) if end_applied else date(2026, 12, 31))

    def test_missing_source_update(self):
        with self.assertRaises(SourceNotFound):
            update_source(REGISTRY_DSN, uuid4(), {"title": "Missing fixture"})

    def test_unavailable_postgres_is_distinct_from_missing_source(self):
        with TemporaryDirectory() as empty_socket_dir:
            unavailable = make_conninfo(host=empty_socket_dir, port=5432, dbname="synthetic_registry")
            with self.assertRaises(RegistryUnavailable):
                update_source(unavailable, uuid4(), {"title": "Unreachable fixture"})
