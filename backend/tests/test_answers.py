from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch
from uuid import uuid4

from httpx import ASGITransport, AsyncClient

from app.answer_store import CorpusUnavailableError
from app.config import Settings
from app.main import create_app
from app.policy_answers import Location


ANSWERS = "/v1/answers"
SCOPE = {"programme": "BEng Computing", "entry_cohort": "2026/27"}
QUESTION = "Where are the resit rules for BEng Computing students who entered in 2026/27?"
DOCUMENT = ("https://www.imperial.ac.uk/media/imperial-college/study/"
            "programme-specifications/computing/2627/G400-BEng-Computing-2026-27.pdf")


class AnswerTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        settings = Settings(_env_file=None, answer_database_url=None)
        self.client = AsyncClient(transport=ASGITransport(app=create_app(settings)), base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)
        self.turn_id = str(uuid4())
        metadata = dict(**SCOPE, source_id=uuid4(), version_id=uuid4(), academic_year="2026/27",
                        title="BEng Computing programme specification", canonical_url=DOCUMENT,
                        content_sha256="f" * 64)
        # Different PDF and printed pagination exposes uses of the wrong page number.
        self.resits = Location(**metadata, chunk_id=uuid4(), topic="resits", section="Resits",
                               page_label="9", viewer_page=11)
        self.progression = Location(**metadata, chunk_id=uuid4(), topic="progression",
                                    section="Progression", page_label="16", viewer_page=18)
        self.store = self.enterContext(patch("app.main.read_locations", autospec=True))
        self.store.return_value = [self.progression, self.resits]

    async def ask(self, question, scope=None):
        data = {"question": question, "turn_id": self.turn_id}
        if scope is not None:
            data["scope"] = scope
        response = await self.client.post(ANSWERS, json=data)
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["turn_id"], self.turn_id)
        self.assertTrue(body["text"].strip())
        self.assertIn("release_id", body)
        return body

    def assert_no_evidence(self, body, *statuses):
        self.assertIn(body["status"], statuses)
        self.assertEqual(body["citations"], [])
        self.assertEqual(body["claims"], [])

    async def test_plain_question_and_scope_fields_locate_same_resit_section(self):
        plain = await self.ask(QUESTION)
        self.turn_id = str(uuid4())
        scoped = await self.ask("Where can I find the resit rules?", SCOPE)
        self.assertEqual(plain["status"], "answered")
        for key in ("status", "text", "citations", "claims", "release_id"):
            self.assertEqual(plain[key], scoped[key], key)
        self.assertEqual(len(plain["citations"]), 1)
        citation = plain["citations"][0]
        self.assertEqual(citation["source_id"], str(self.resits.source_id))
        self.assertEqual(citation["version_id"], str(self.resits.version_id))
        self.assertEqual(citation["chunk_id"], str(self.resits.chunk_id))
        self.assertEqual(citation["section"], "Resits")
        self.assertEqual(citation["title"], self.resits.title)
        self.assertEqual(citation["page_label"], "9")
        self.assertEqual(citation["viewer_page"], 11)
        self.assertEqual(citation["url"], DOCUMENT + "#page=11")
        self.assertIn("Resits", plain["text"])
        self.assertIn("9", plain["text"])
        self.assertEqual(plain["claims"], [{"text": plain["text"], "chunk_ids": [citation["chunk_id"]]}])

    async def test_progression_selects_its_own_location(self):
        body = await self.ask("Where can I find the progression requirements?", SCOPE)
        self.assertEqual(body["status"], "answered")
        self.assertEqual([c["chunk_id"] for c in body["citations"]], [str(self.progression.chunk_id)])

    async def test_missing_scope_requires_clarification(self):
        for scope in (None, {"programme": "BEng Computing", "academic_year": "2026/27"}):
            with self.subTest(scope=scope):
                self.assert_no_evidence(await self.ask("Where can I find the resit rules?", scope), "clarify")

    async def test_uncovered_topic_and_personal_eligibility_are_unsupported(self):
        for question in ("Where can I find the library opening hours?", "Am I eligible for a resit?"):
            with self.subTest(question=question):
                self.assert_no_evidence(await self.ask(question, SCOPE), "unsupported")

    async def test_question_scope_cannot_be_overridden_by_supported_form_values(self):
        questions = (
            QUESTION.replace("BEng", "MEng"),
            QUESTION.replace("2026/27", "2025/26"),
        )
        for question in questions:
            for scope in (None, SCOPE):
                with self.subTest(question=question, scope=scope):
                    self.assert_no_evidence(await self.ask(question, scope), "unsupported", "clarify")

    async def test_missing_resit_section_cannot_be_answered_from_progression(self):
        self.store.return_value = [self.progression]
        self.assert_no_evidence(await self.ask(QUESTION), "unsupported")

    async def test_readiness_and_answer_both_report_store_outage(self):
        ready = await self.client.get("/health/ready")
        self.assertEqual((ready.status_code, ready.json()), (200, {"status": "ready"}))
        self.store.side_effect = CorpusUnavailableError()
        for response in (await self.client.get("/health/ready"),
                         await self.client.post(ANSWERS, json={"turn_id": self.turn_id, "question": QUESTION})):
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["code"], "corpus_unavailable")
            self.assertNotIn(QUESTION, response.text)

    async def test_openapi_advertises_success_and_unavailable_responses(self):
        response = await self.client.get("/openapi.json")
        self.assertEqual(response.status_code, 200)
        paths = response.json()["paths"]
        for path, method in ((ANSWERS, "post"), ("/health/ready", "get")):
            with self.subTest(path=path):
                responses = paths[path][method]["responses"]
                for code in ("200", "503"):
                    self.assertIn("schema", responses[code]["content"]["application/json"])
        self.assertIn("422", paths[ANSWERS]["post"]["responses"])
