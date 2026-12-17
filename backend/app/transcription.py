"""Send one short WAV recording to Cloudflare Workers AI."""
from base64 import b64encode

import httpx

from .config import Settings


class TranscriptionUnavailable(Exception):
    """The provider is unconfigured or failed to return a transcript."""


async def transcribe(audio: bytes, settings: Settings) -> str:
    """Return only the transcript. Keep provider errors and credentials private."""
    account = settings.cloudflare_account_id
    token = settings.cloudflare_api_token
    if not account or not token:
        raise TranscriptionUnavailable()

    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{settings.transcription_model}"
    headers = {"Authorization": f"Bearer {token.get_secret_value()}"}
    # Whisper Turbo expects base64 audio inside its JSON request.
    payload = {"audio": b64encode(audio).decode("ascii"), "task": "transcribe", "vad_filter": True}
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        body = response.json()
        if body["success"] is not True:
            raise TranscriptionUnavailable()
        text = body["result"]["text"]
        if not isinstance(text, str):
            raise TranscriptionUnavailable()
        return text.strip()
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise TranscriptionUnavailable() from None
