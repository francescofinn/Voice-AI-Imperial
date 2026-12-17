"""Test the complete HTTP path using synthetic PCM and a fake Cloudflare response."""
import base64
import io
import json
import wave
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

import httpx

from app.config import Settings
from app.main import create_app


def recording(rate=16000, frames=1600):
    """Construct a valid WAV independently of the browser encoder."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setparams((1, 2, rate, frames, "NONE", "PCM"))
        wav.writeframes(bytes(frames * 2))
    return buffer.getvalue()


class TranscriptionTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        settings = Settings(_env_file=None, cloudflare_account_id="a" * 32,
                            cloudflare_api_token="fixture-token")
        self.app = create_app(settings)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)
        # Patch only the provider transport so FastAPI still handles every request.
        self.provider = self.enterContext(patch("httpx.AsyncHTTPTransport.handle_async_request"))

    async def upload(self, data, media="audio/wav"):
        return await self.client.post("/v1/transcriptions", content=data, headers={"Content-Type": media})

    async def test_transcript(self):
        self.provider.return_value = httpx.Response(200, json={"success": True, "result": {"text": " Hello "}})
        audio = recording()
        result = await self.upload(audio)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json(), {"text": "Hello"})
        self.assertEqual(result.headers["cache-control"], "no-store")
        request = self.provider.call_args.args[0]
        self.assertTrue(request.url.path.endswith("/ai/run/@cf/openai/whisper-large-v3-turbo"))
        self.assertEqual(request.headers["authorization"], "Bearer fixture-token")
        self.assertEqual(base64.b64decode(json.loads(request.content)["audio"]), audio)

    async def test_invalid_uploads_never_reach_provider(self):
        self.assertEqual((await self.upload(b"test", "text/plain")).status_code, 415)
        for data in (b"", b"fake", recording(8000), recording(frames=0), recording()[:-5]):
            self.assertEqual((await self.upload(data)).status_code, 422)
        self.assertEqual((await self.upload(recording(frames=960001))).status_code, 413)
        self.assertEqual((await self.upload(bytes(2000000))).status_code, 413)
        self.provider.assert_not_called()

    async def test_no_speech(self):
        self.provider.return_value = httpx.Response(200, json={"success": True, "result": {"text": " "}})
        self.assertEqual((await self.upload(recording())).status_code, 422)

    async def test_provider_errors_are_private(self):
        for reply in (httpx.Response(429, text="private"), httpx.Response(200, json={"success": False}),
                      httpx.Response(200, text="invalid"), httpx.ReadTimeout("private")):
            self.provider.side_effect = [reply]
            response = await self.upload(recording())
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json(), {"detail": "Transcription unavailable."})

    async def test_missing_credentials(self):
        self.app.state.settings.cloudflare_api_token = None
        self.assertEqual((await self.upload(recording())).status_code, 503)
        self.provider.assert_not_called()
