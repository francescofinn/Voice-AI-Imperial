import json
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from app.answer_models import AnswerRequest
from app.config import Settings
from app.generated_answers import generate_answer, GenerationUnavailable


class GeneratedAnswerTests(TestCase):
    def setUp(self):
        self.turn = AnswerRequest(turn_id=uuid4(), question="How can I request a review?")
        self.settings = Settings(_env_file=None, answer_model="test-model", openai_api_key="fixture")
        self.row = dict(chunk_id=uuid4(), source_id=uuid4(), version_id=uuid4(), title="Fixture",
                        content="Submit the review form.", heading="Review", page_label="3",
                        viewer_page=5, academic_year=None, content_sha256="0" * 64,
                        canonical_url="https://www.imperial.ac.uk/fixture.pdf")
        self.retrieve = self.enterContext(patch("app.generated_answers.retrieve", return_value=[self.row]))
        self.provider = self.enterContext(patch("app.generated_answers.httpx.post"))

    def answer(self, identifier, quote):
        sentence = dict(text="Use the review form.", chunk_id=str(identifier), quote=quote)
        draft = dict(status="answered", clarification="", sentences=[sentence])
        self.provider.return_value.json.return_value = {"choices": [{"message": {"content": json.dumps(draft)}}]}
        return generate_answer(self.turn, self.settings)

    def test_generated_text_and_server_built_citation(self):
        answer = self.answer(self.row["chunk_id"], self.row["content"])
        self.assertEqual(answer.text, "Use the review form.")
        self.assertEqual(answer.claims[0].chunk_ids, [self.row["chunk_id"]])
        self.assertEqual(answer.citations[0].url, self.row["canonical_url"] + "#page=5")
        prompt = json.loads(self.provider.call_args.kwargs["json"]["messages"][1]["content"])
        self.assertEqual(prompt["question"], self.turn.question)
        self.assertEqual(prompt["passages"][0]["content"], self.row["content"])

    def test_unknown_chunk_or_unmatched_quote_abstains(self):
        for key, quote in [(uuid4(), self.row["content"]), (self.row["chunk_id"], "Unseen text")]:
            self.assertEqual(self.answer(key, quote).status, "unsupported")

    def test_no_matches_skip_model(self):
        self.retrieve.return_value = []
        self.assertEqual(generate_answer(self.turn, self.settings).status, "unsupported")
        self.provider.assert_not_called()

    def test_invalid_provider_response_is_service_error(self):
        self.provider.return_value.json.return_value = {}
        with self.assertRaises(GenerationUnavailable):
            generate_answer(self.turn, self.settings)
