"""Integration tests. Use an empty, disposable PostgreSQL 15+ database owned by the test login."""

import os
from pathlib import Path
from unittest import IsolatedAsyncioTestCase, TestCase, skipUnless
from uuid import uuid4

import psycopg
from httpx import ASGITransport, AsyncClient
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row

from app.config import Settings
from app.main import create_app


TEST_DSN = os.getenv("POLICY_DESK_TEST_EMPTY_CORPUS_DSN")
READER_DSN = os.getenv("POLICY_DESK_TEST_ANSWER_READER_DSN")
MIGRATION = (Path(__file__).resolve().parents[2] / "supabase" / "migrations"
             / "202612070001_policy_answer_locations.sql")
URL = ("https://www.imperial.ac.uk/media/imperial-college/study/"
       "programme-specifications/computing/2627/G400-BEng-Computing-2026-27.pdf")
DIGEST = "e5eadf2d2532b688781713d0083dcfae507d248031c46938548e616837cbfc9b"
ANCHORS = ("Resits\nWITH THE EXCEPTION\u00a0OF COMPUTING PRACTICAL\n"
           "Progression\nIn order to progress to the next level of study")


def install_fixture(db):
    db.execute("""
        CREATE TABLE public.sources (id uuid PRIMARY KEY, canonical_url text, collect boolean);
        CREATE TABLE public.source_versions (
            id uuid PRIMARY KEY, source_id uuid REFERENCES public.sources, academic_year text,
            content_sha256 text, media_type text, review_status text, is_current boolean
        );
        CREATE TABLE public.chunks (
            id uuid PRIMARY KEY, version_id uuid REFERENCES public.source_versions,
            page_index integer, page_end integer, page_label text, content text, fts tsvector
        );
        ALTER TABLE public.sources ENABLE ROW LEVEL SECURITY;
        ALTER TABLE public.source_versions ENABLE ROW LEVEL SECURITY;
        ALTER TABLE public.chunks ENABLE ROW LEVEL SECURITY;
    """)
    source, version, chunk = uuid4(), uuid4(), uuid4()
    db.execute("INSERT INTO public.sources VALUES (%s, %s, true)", (source, URL))
    db.execute("""INSERT INTO public.source_versions VALUES
        (%s, %s, '2026/27', %s, 'application/pdf', 'approved', true)""",
        (version, source, DIGEST))
    db.execute("""INSERT INTO public.chunks VALUES
        (%s, %s, 11, 11, '11', %s, to_tsvector('english', %s))""",
        (chunk, version, ANCHORS, ANCHORS))
    db.execute(MIGRATION.read_text())
    return source, version, chunk


@skipUnless(TEST_DSN, "requires POLICY_DESK_TEST_EMPTY_CORPUS_DSN for a disposable empty database")
class AnswerViewTests(TestCase):
    def setUp(self):
        self.db = psycopg.connect(TEST_DSN, row_factory=dict_row)
        self.addCleanup(self.db.close)  # Roll back fixture tables, grants and data together.
        self.source, self.version, self.chunk = install_fixture(self.db)

    def locations(self):
        return self.db.execute("SELECT * FROM policy_answer_api.verified_locations ORDER BY topic").fetchall()

    def test_reapply_and_read_exact_metadata(self):
        self.db.execute(MIGRATION.read_text())
        self.db.execute("SET LOCAL ROLE policy_desk_answer_reader")
        common = dict(programme="BEng Computing", entry_cohort="2026/27", source_id=self.source,
                      version_id=self.version, chunk_id=self.chunk, academic_year="2026/27",
                      page_label="11", viewer_page=11, canonical_url=URL, content_sha256=DIGEST,
                      title="BEng Computing (G400) programme specification")
        self.assertEqual(self.locations(), [common | dict(topic="progression", section="Progression"),
                                            common | dict(topic="resits", section="Resits")])

    def test_reader_rights_and_public_access(self):
        role = self.db.execute("""SELECT rolcanlogin FROM pg_roles
                               WHERE rolname = 'policy_desk_answer_reader'""").fetchone()
        self.assertFalse(role["rolcanlogin"])
        self.db.execute("SET LOCAL ROLE policy_desk_answer_reader")
        privileges = self.db.execute("""
            SELECT has_schema_privilege('policy_answer_api', 'USAGE') AS use_schema,
                   has_schema_privilege('policy_answer_api', 'CREATE') AS create_objects,
                   has_table_privilege('policy_answer_api.verified_locations', 'SELECT') AS read_view,
                   has_table_privilege('policy_answer_api.verified_locations',
                                       'INSERT,UPDATE,DELETE,TRUNCATE') AS write_view
        """).fetchone()
        self.assertEqual(privileges, dict(use_schema=True, create_objects=False, read_view=True, write_view=False))
        for table in ("public.sources", "public.source_versions", "public.chunks"):
            privileges = self.db.execute("SELECT has_any_column_privilege(%s, 'SELECT,INSERT,UPDATE,REFERENCES') "
                                         "OR has_table_privilege(%s, 'DELETE,TRUNCATE,TRIGGER') AS allowed",
                                         (table, table)).fetchone()
            self.assertFalse(privileges["allowed"], table)
        self.db.execute("RESET ROLE")
        self.db.execute("CREATE ROLE answer_test_unrelated NOLOGIN")
        self.db.execute("SET LOCAL ROLE answer_test_unrelated")
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            self.locations()

    def test_withdrawal_and_document_or_locator_drift(self):
        mutations = [
            "UPDATE public.sources SET collect = false",
            "UPDATE public.sources SET canonical_url = canonical_url || '?other'",
            "UPDATE public.source_versions SET review_status = 'pending'",
            "UPDATE public.source_versions SET is_current = false",
            "UPDATE public.source_versions SET academic_year = '2025/26'",
            "UPDATE public.source_versions SET media_type = 'text/html'",
            "UPDATE public.source_versions SET content_sha256 = repeat('0',64)",
            "UPDATE public.chunks SET page_index = 10",
            "UPDATE public.chunks SET page_end = 12",
            "UPDATE public.chunks SET page_label = '12'",
            "UPDATE public.chunks SET fts = to_tsvector('english','unrelated')",
            "UPDATE public.chunks SET content = 'resits progression'",
            "DELETE FROM public.chunks",
            "INSERT INTO public.chunks SELECT gen_random_uuid(), version_id, page_index, page_end, "
            "page_label, content, fts FROM public.chunks",
            "INSERT INTO public.source_versions SELECT gen_random_uuid(), source_id, academic_year, "
            "repeat('0',64), media_type, review_status, is_current FROM public.source_versions",
        ]
        for mutation in mutations:
            with self.subTest(mutation=mutation), self.db.transaction(force_rollback=True):
                self.db.execute(mutation)
                self.assertEqual(self.locations(), [])

    def test_each_topic_needs_its_own_verified_section(self):
        self.db.execute("UPDATE public.chunks SET content = replace(content, 'level of study', '')")
        self.assertEqual([row["topic"] for row in self.locations()], ["resits"])


@skipUnless(TEST_DSN and READER_DSN, "requires disposable owner and answer-reader test DSNs")
class AnswerDatabaseHTTPTests(IsolatedAsyncioTestCase):
    async def test_reader_serves_and_withdraws_a_citation(self):
        # Use a fresh database so the real reader can see the owner's committed fixtures.
        # Both DSNs must address the same test cluster. The owner needs CREATEDB.
        name = f"answer_http_{uuid4().hex}"
        admin = self.enterContext(psycopg.connect(TEST_DSN, autocommit=True))
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        self.addCleanup(admin.execute, sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))
        owner = make_conninfo(TEST_DSN, dbname=name)
        reader = make_conninfo(READER_DSN, dbname=name)
        with psycopg.connect(owner) as db:
            source, version, chunk = install_fixture(db)
        with psycopg.connect(reader) as db:
            self.assertEqual(db.execute("""SELECT pg_has_role(current_user, 'policy_desk_answer_reader', 'USAGE'),
                    has_any_column_privilege('public.chunks','SELECT')""").fetchone(), (True, False))

        settings = Settings(_env_file=None, answer_database_url=reader)
        request = {"turn_id": str(uuid4()), "question": "Where can I find the resit rules?",
                   "scope": {"programme": "BEng Computing", "entry_cohort": "2026/27"}}
        async with AsyncClient(transport=ASGITransport(app=create_app(settings)), base_url="http://test") as client:
            self.assertEqual((await client.get("/health/ready")).status_code, 200)
            result = await client.post("/v1/answers", json=request)
            self.assertEqual(result.status_code, 200, result.text)
            answer = result.json()
            self.assertEqual((answer["status"], answer["turn_id"]), ("answered", request["turn_id"]))
            citation, = answer["citations"]
            self.assertEqual([citation[k] for k in ("source_id", "version_id", "chunk_id")],
                             [str(source), str(version), str(chunk)])
            self.assertEqual((citation["section"], citation["page_label"], citation["url"]),
                             ("Resits", "11", URL + "#page=11"))
            self.assertEqual(citation["content_sha256"], DIGEST)
            self.assertEqual(answer["claims"], [{"text": answer["text"], "chunk_ids": [str(chunk)]}])
            with psycopg.connect(owner) as db:
                db.execute("UPDATE public.sources SET collect = false WHERE id = %s", (source,))
            for result in (await client.get("/health/ready"), await client.post("/v1/answers", json=request)):
                self.assertEqual((result.status_code, result.json()["code"]), (503, "corpus_unavailable"))
