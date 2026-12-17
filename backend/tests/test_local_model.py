"""Exercise local inference through FastAPI with a fictional retrieval result."""
import json
import os
from unittest import IsolatedAsyncioTestCase, skipUnless
from unittest.mock import patch
from uuid import UUID, uuid4

import httpx

from app.config import Settings
from app.main import create_app


class LocalModelTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        # Disable dotenv and explicitly select the loopback provider.
        settings = Settings(_env_file=None, answer_provider="local", answer_model="policy-local",
                            openai_api_key=None, answer_database_url=None)
        transport = httpx.ASGITransport(app=create_app(settings))
        self.client = httpx.AsyncClient(transport=transport, base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)
        self.turn = {"turn_id": str(uuid4()), "question": "When is the fictional review deadline?"}
        self.row = dict(chunk_id=UUID(int=1), source_id=UUID(int=2), version_id=UUID(int=3),
                        title="Fictional course handbook", heading="Review requests",
                        content="The fictional review deadline is 15 March.",
                        page_label="iv", viewer_page=6, academic_year="2026/27",
                        content_sha256="0" * 64, canonical_url="https://example.org/fiction.pdf")
        self.reader = self.enterContext(patch("app.generated_answers.retrieve", return_value=[self.row]))

    async def test_local_request_and_citation(self):
        sentence = {"chunk_id": "1", "quote": self.row["content"], "text": "Apply by 15 March."}
        draft = {"status": "answered", "clarification": "", "sentences": [sentence]}
        with patch("app.generated_answers.httpx.post") as provider:
            provider.return_value.json.return_value = {
                "choices": [{"message": {"content": json.dumps(draft)}}]
            }
            response = await self.client.post("/v1/answers", json=self.turn)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["citations"][0]["url"], "https://example.org/fiction.pdf#page=6")
        self.assertEqual(response.json()["claims"][0]["chunk_ids"], [str(self.row["chunk_id"])])
        self.assertEqual(provider.call_args.args[0], "http://127.0.0.1:8080/v1/chat/completions")
        self.assertEqual(provider.call_args.kwargs["headers"], {})
        self.assertFalse(provider.call_args.kwargs["trust_env"])

    async def test_model_timeout(self):
        with patch("app.generated_answers.httpx.post", side_effect=httpx.ReadTimeout("timeout")):
            response = await self.client.post("/v1/answers", json=self.turn)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["code"], "generation_unavailable")

    async def test_empty_search_does_not_call_model(self):
        self.reader.return_value = []
        with patch("app.generated_answers.httpx.post") as provider:
            response = await self.client.post("/v1/answers", json=self.turn)
        self.assertEqual(response.json()["status"], "unsupported")
        provider.assert_not_called()

    @skipUnless(os.getenv("RUN_LOCAL_MODEL") == "1", "requires a running local llama-server")
    async def test_live_local_model(self):
        # Only PostgreSQL is replaced here. The actual model must supply the deadline and quote.
        response = await self.client.post("/v1/answers", json=self.turn)
        print(json.dumps(response.json(), indent=2))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "answered")
        self.assertIn("15 March", response.json()["text"])
        self.assertEqual(response.json()["citations"][0]["chunk_id"], str(self.row["chunk_id"]))
