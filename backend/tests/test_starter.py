from unittest import IsolatedAsyncioTestCase
from uuid import uuid4

from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.main import create_app


class StarterTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        settings = Settings(_env_file=None, answer_database_url=None, allowed_origins=["http://localhost:3000"])
        self.client = AsyncClient(transport=ASGITransport(app=create_app(settings)), base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)
        self.turn = {"turn_id": str(uuid4()), "question": "Which rules apply to my cohort?"}

    async def test_live_and_ready_have_different_meanings(self):
        live = await self.client.get("/health/live")
        self.assertEqual((live.status_code, live.json()), (200, {"status": "ok"}))
        ready = await self.client.get("/health/ready")
        self.assertEqual(ready.status_code, 503)
        self.assertEqual(ready.json()["code"], "corpus_unavailable")

    async def test_valid_question_with_and_without_scope(self):
        for extra in ({}, {"scope": {"entry_cohort": "2026/27", "programme": "Computing"}}):
            with self.subTest(extra=extra):
                response = await self.client.post("/v1/answers", json=self.turn | extra)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json()["code"], "corpus_unavailable")
                self.assertNotIn(self.turn["question"], response.text)

    async def test_invalid_inputs_fail_before_retrieval(self):
        for values in ({"question": "   "}, {"question": "a" * 1501}, {"turn_id": "bad"},
                       {"scope": {"entry_cohort": ""}}, {"scope": {"unknown": "value"}}):
            with self.subTest(keys=list(values)):
                response = await self.client.post("/v1/answers", json=self.turn | values)
                self.assertEqual(response.status_code, 422)

    async def test_cors_uses_configured_origins(self):
        for origin, allowed in (("http://localhost:3000", True), ("https://other.invalid", False)):
            with self.subTest(origin=origin):
                response = await self.client.options("/v1/answers", headers={
                    "Origin": origin, "Access-Control-Request-Method": "POST"
                })
                self.assertEqual(response.headers.get("access-control-allow-origin"), origin if allowed else None)
