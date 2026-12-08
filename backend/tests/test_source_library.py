"""Local HTTP contract tests with fictional documents and an injected adapter."""
from unittest import IsolatedAsyncioTestCase
from uuid import UUID

from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.main import create_app
from app.source_library_store import (
    HtmlLocator, PdfLocator, SourceChunk, SourceEdition, SourceStoreUnavailable,
)


TOKEN = "fictional-test-token-" + "x" * 32
URL = "https://example.org/fictional-policy"
HISTORICAL, PDF, HTML, HIDDEN, PDF_CHUNK, HTML_CHUNK = [UUID(int=i) for i in range(1, 7)]


def edition(version_id, *, current=True):
    return SourceEdition(source_id=UUID(int=10 if version_id == HTML else 9),
                         version_id=version_id, title="Fictional policy", canonical_url=URL,
                         academic_year="2026/27", scope="Pilot", edition="1", is_current=current)


class FictionalReader:
    def __init__(self):
        self.editions = {row.version_id: row for row in (
            edition(HISTORICAL, current=False), edition(PDF), edition(HTML),
        )}
        self.chunks = {
            (HISTORICAL, PDF_CHUNK): SourceChunk(
                version_id=HISTORICAL, chunk_id=PDF_CHUNK, excerpt="Fictional PDF passage",
                section="Exams", locator=PdfLocator(page_label="iv", viewer_page=7),
            ),
            (HTML, HTML_CHUNK): SourceChunk(
                version_id=HTML, chunk_id=HTML_CHUNK, excerpt="Fictional HTML passage",
                section="Review", locator=HtmlLocator(heading="Review", url=URL + "#review"),
            ),
        }
        self.unavailable = False

    def check_available(self):
        if self.unavailable:
            raise SourceStoreUnavailable()

    def list_editions(self, after, count):
        self.check_available()
        return [self.editions[key] for key in sorted(self.editions)
                if self.editions[key].is_current and (after is None or key > after)][:count]

    def get_edition(self, version_id):
        self.check_available()
        return self.editions.get(version_id)

    def get_chunk(self, version_id, chunk_id):
        self.check_available()
        return self.chunks.get((version_id, chunk_id))


class SourceLibraryTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.reader = FictionalReader()
        app = create_app(Settings(pilot_library_token=TOKEN), source_reader=self.reader)
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test",
                                  headers={"Authorization": f"Bearer {TOKEN}"})
        self.addAsyncCleanup(self.client.aclose)

    async def test_list_paginates_current_editions_by_version_id(self):
        first = await self.client.get("/v1/sources", params={"limit": 1})
        self.assertEqual(first.status_code, 200)
        self.assertEqual([row["version_id"] for row in first.json()["items"]], [str(PDF)])
        cursor = first.json()["next_cursor"]
        self.assertIsInstance(cursor, str)
        second = await self.client.get("/v1/sources", params={"limit": 1, "cursor": cursor})
        self.assertEqual(second.status_code, 200)
        self.assertEqual([row["version_id"] for row in second.json()["items"]], [str(HTML)])
        self.assertIsNone(second.json()["next_cursor"])

    async def test_exact_historical_edition_and_pdf_locator(self):
        historical = await self.client.get(f"/v1/sources/{HISTORICAL}")
        self.assertEqual(historical.status_code, 200)
        self.assertFalse(historical.json()["is_current"])
        self.assertEqual(historical.json()["version_id"], str(HISTORICAL))
        chunk = await self.client.get(f"/v1/sources/{HISTORICAL}/chunks/{PDF_CHUNK}")
        self.assertEqual(chunk.status_code, 200)
        self.assertEqual(chunk.json()["locator"], {"kind": "pdf", "page_label": "iv", "viewer_page": 7})
        self.assertEqual(chunk.json()["excerpt"], "Fictional PDF passage")

    async def test_html_heading_and_anchor(self):
        response = await self.client.get(f"/v1/sources/{HTML}/chunks/{HTML_CHUNK}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["locator"], {"kind": "html", "heading": "Review", "url": URL + "#review"})

    async def test_invalid_inputs(self):
        for path in ("/v1/sources?limit=0", "/v1/sources?limit=101",
                     "/v1/sources?cursor=" + "!" * 22, "/v1/sources?cursor=",
                     "/v1/sources/no", f"/v1/sources/{PDF}/chunks/no"):
            with self.subTest(path=path):
                self.assertEqual((await self.client.get(path)).status_code, 422)

    async def test_hidden_and_mismatched_records(self):
        for path in (f"/v1/sources/{HIDDEN}", f"/v1/sources/{HIDDEN}/chunks/{PDF_CHUNK}",
                     f"/v1/sources/{PDF}/chunks/{PDF_CHUNK}"):
            self.assertEqual((await self.client.get(path)).status_code, 404)

    async def test_healthy_empty_library(self):
        self.reader.editions.clear()
        response = await self.client.get("/v1/sources")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"items": [], "next_cursor": None})

    async def test_unavailable_store_and_pilot_authentication(self):
        self.reader.unavailable = True
        for path in ("/v1/sources", f"/v1/sources/{PDF}", f"/v1/sources/{PDF}/chunks/{PDF_CHUNK}"):
            self.assertEqual((await self.client.get(path)).status_code, 503)
        response = await self.client.get("/v1/sources", headers={"Authorization": "Bearer incorrect"})
        self.assertEqual(response.status_code, 401)
