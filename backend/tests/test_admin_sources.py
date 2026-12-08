from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch
from uuid import uuid4

from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from app import registry_store
from app.config import Settings
from app.main import create_app


SOURCES = "/v1/admin/sources"
# Synthetic credentials. Store calls are replaced before any request is sent.
TOKEN = "test-operator-token-for-source-registration"
DSN = "postgresql://test:synthetic-password@db.invalid/policy"
REGISTRATION = {
    "canonical_url": "https://example.org/policy/regulations",
    "title": "Example taught programme regulations",
    "publisher": "Example Academic Registry",
    "scope": "Taught programmes, 2026/27",
    "permitted_uses": "Index and quote clauses for this teaching pilot",
}


class AdminSourceTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.source_id = uuid4()
        self.key = uuid4()
        self.detail_url = f"{SOURCES}/{self.source_id}"
        self.auth = {"Authorization": f"Bearer {TOKEN}"}
        self.post_headers = self.auth | {"Idempotency-Key": str(self.key)}
        self.client = self.make_client()
        self.create = self.enterContext(patch.object(registry_store, "create_source", autospec=True))
        self.update = self.enterContext(patch.object(registry_store, "update_source", autospec=True))
        self.create.return_value = self.update.return_value = self.source_id

    def make_client(self, **overrides):
        values = {"operator_token": TOKEN, "registry_database_url": DSN} | overrides
        settings = Settings(_env_file=None, **values)
        client = AsyncClient(transport=ASGITransport(app=create_app(settings)), base_url="http://test")
        self.addAsyncCleanup(client.aclose)
        return client

    async def test_register_and_replay_pass_same_key_and_defaults(self):
        for _ in range(2):
            response = await self.client.post(SOURCES, headers=self.post_headers, json=REGISTRATION)
            self.assertEqual((response.status_code, response.json()), (201, {"source_id": str(self.source_id)}))
        self.assertEqual(self.create.call_count, 2)
        expected = REGISTRATION | {"effective_from": None, "effective_until": None, "collection_enabled": True}
        for call in self.create.call_args_list:
            self.assertEqual(call.args, (DSN, self.key, expected))

    async def test_register_disabled_source_with_effective_dates(self):
        data = REGISTRATION | {
            "effective_from": "2026-09-01", "effective_until": "2027-08-31", "collection_enabled": False,
        }
        response = await self.client.post(SOURCES, headers=self.post_headers, json=data)
        self.assertEqual(response.status_code, 201)
        self.create.assert_called_once_with(DSN, self.key, data)

    async def test_partial_update_changes_only_supplied_fields(self):
        for changes in (
            {"publisher": "Revised Registry"},
            {"canonical_url": "https://example.org/policy/replacement", "effective_from": "2026-10-01"},
            {"effective_until": None, "collection_enabled": False},
            {"effective_from": None, "effective_until": None},
        ):
            with self.subTest(changes=changes):
                response = await self.client.patch(self.detail_url, headers=self.auth, json=changes)
                self.assertEqual((response.status_code, response.json()), (200, {"source_id": str(self.source_id)}))
                self.update.assert_called_with(DSN, self.source_id, changes)

    async def test_writes_require_operator_configuration_and_valid_bearer(self):
        for action, path, body in (("POST", SOURCES, REGISTRATION), ("PATCH", self.detail_url, {"title": "New"})):
            for header in (None, "Bearer incorrect", "Basic not-an-operator"):
                headers = {"Idempotency-Key": str(self.key)}
                if header:
                    headers["Authorization"] = header
                with self.subTest(action=action, header=header):
                    result = await self.client.request(action, path, headers=headers, json=body)
                    self.assertEqual(result.status_code, 401)
            for missing in ("operator_token", "registry_database_url"):
                with self.subTest(action=action, missing=missing):
                    client = self.make_client(**{missing: None})
                    result = await client.request(action, path, headers=self.post_headers, json=body)
                    self.assertEqual(result.status_code, 503)
                    self.assertNotIn(TOKEN, result.text)
                    self.assertNotIn(DSN, result.text)
        self.create.assert_not_called()
        self.update.assert_not_called()

    def test_short_operator_token_is_rejected(self):
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, operator_token="too-short")

    async def test_creation_requires_uuid_idempotency_key(self):
        for headers in (self.auth, self.auth | {"Idempotency-Key": "invalid-uuid"}):
            response = await self.client.post(SOURCES, headers=headers, json=REGISTRATION)
            self.assertEqual(response.status_code, 422)
        self.create.assert_not_called()

    async def test_openapi_documents_operator_authentication_and_source_contracts(self):
        response = await self.client.get("/openapi.json")
        self.assertEqual(response.status_code, 200)
        schema = response.json()
        post = schema["paths"][SOURCES]["post"]
        patch_route = schema["paths"][f"{SOURCES}/{{source_id}}"]["patch"]
        schemes = schema["components"]["securitySchemes"]
        for operation, success_status in ((post, "201"), (patch_route, "200")):
            scheme_names = {name for requirement in operation["security"] for name in requirement}
            self.assertTrue(any(schemes[name].get("scheme") == "bearer" for name in scheme_names))
            self.assertIn(success_status, operation["responses"])
            self.assertIn("422", operation["responses"])
        key = next(p for p in post["parameters"] if p["name"].lower() == "idempotency-key")
        self.assertEqual((key["in"], key["required"], key["schema"]["format"]), ("header", True, "uuid"))
        for operation, required in ((post, set(REGISTRATION)), (patch_route, set())):
            reference = operation["requestBody"]["content"]["application/json"]["schema"]["$ref"]
            body = schema["components"]["schemas"][reference.split("/")[-1]]
            self.assertEqual(set(body.get("required", [])), required)
            self.assertFalse(body["additionalProperties"])

    async def test_creation_requires_complete_registration(self):
        for field in REGISTRATION:
            with self.subTest(missing=field):
                remaining = {name: value for name, value in REGISTRATION.items() if name != field}
                response = await self.client.post(SOURCES, headers=self.post_headers, json=remaining)
                self.assertEqual(response.status_code, 422)
        self.create.assert_not_called()

    async def test_reject_invalid_metadata_on_both_routes(self):
        invalid = [
            {"canonical_url": "http://example.org/policy"},
            {"canonical_url": "https://example.org/policy#clause"},
            {"unknown_field": "unexpected"},
            {"effective_from": "not-a-date"},
            {"effective_from": 0},
            {"effective_until": "2027-08-31T00:00:00Z"},
            {"effective_from": False},
            {"collection_enabled": None},
            {"collection_enabled": "false"},
            {"effective_from": "2027-09-01", "effective_until": "2026-08-31"},
        ]
        for field in REGISTRATION:
            invalid.extend(({field: None}, {field: "  "}))
        for fields in invalid:
            with self.subTest(fields=fields):
                create = await self.client.post(SOURCES, headers=self.post_headers, json=REGISTRATION | fields)
                update = await self.client.patch(self.detail_url, headers=self.auth, json=fields)
                self.assertEqual((create.status_code, update.status_code), (422, 422))
        self.create.assert_not_called()
        self.update.assert_not_called()

    async def test_invalid_urls_keep_field_location_without_echoing_credentials(self):
        url = "https://user:private-url-password@example.org/policy"
        for method, path, body in (("POST", SOURCES, REGISTRATION), ("PATCH", self.detail_url, {})):
            with self.subTest(method=method):
                response = await self.client.request(
                    method, path, headers=self.post_headers, json=body | {"canonical_url": url},
                )
                self.assertEqual(response.status_code, 422)
                fields = [item["loc"][:2] for item in response.json()["detail"]]
                self.assertIn(["body", "canonical_url"], fields)
                self.assertNotIn("private-url-password", response.text)
        self.create.assert_not_called()
        self.update.assert_not_called()

    async def test_empty_patch_and_invalid_path_uuid_fail_before_store(self):
        for path, body in ((self.detail_url, {}), (f"{SOURCES}/bad-id", {"collection_enabled": False})):
            response = await self.client.patch(path, headers=self.auth, json=body)
            self.assertEqual(response.status_code, 422)
        self.update.assert_not_called()

    async def test_store_errors_return_safe_http_responses(self):
        diagnostic = "private-registry-diagnostic"
        for action, path, body, store, error, status in (
            ("POST", SOURCES, REGISTRATION, self.create, registry_store.SourceConflict, 409),
            ("POST", SOURCES, REGISTRATION, self.create, registry_store.RegistryUnavailable, 503),
            ("PATCH", self.detail_url, {"title": "Revised"}, self.update, registry_store.SourceNotFound, 404),
            ("PATCH", self.detail_url, {"canonical_url": REGISTRATION["canonical_url"]},
             self.update, registry_store.SourceConflict, 409),
            ("PATCH", self.detail_url, {"effective_until": "2026-01-01"},
             self.update, registry_store.InvalidSourceDates, 422),
            ("PATCH", self.detail_url, {"title": "Revised"}, self.update, registry_store.RegistryUnavailable, 503),
        ):
            with self.subTest(action=action, error=error.__name__):
                store.side_effect = error(diagnostic)
                response = await self.client.request(action, path, headers=self.post_headers, json=body)
                self.assertEqual(response.status_code, status)
                self.assertNotIn(diagnostic, response.text)
                self.assertNotIn(TOKEN, response.text)
                self.assertNotIn(DSN, response.text)
