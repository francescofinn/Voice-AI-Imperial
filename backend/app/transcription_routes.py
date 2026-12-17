"""Bounded, in-memory speech uploads for the question composer."""
import io
import struct
import wave

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from .transcription import TranscriptionUnavailable, transcribe


router = APIRouter(tags=["Transcription"])
MAX_SECONDS = 60
MAX_BYTES = MAX_SECONDS * 16000 * 2 + 4096  # Mono 16-bit audio plus WAV metadata.


class Transcript(BaseModel):
    text: str


def validate_wav(audio: bytes) -> None:
    """Check the container, sample format, duration and actual PCM payload."""
    try:
        with wave.open(io.BytesIO(audio), "rb") as wav:
            if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, 16000):
                raise HTTPException(422, "Use mono 16-bit PCM WAV at 16 kHz.")
            frames = wav.getnframes()
            if frames > MAX_SECONDS * 16000:
                raise HTTPException(413, "Record up to 60 seconds.")
            if not frames or len(wav.readframes(frames)) != frames * 2:
                raise HTTPException(422, "Empty or incomplete recording.")
    except (EOFError, wave.Error, struct.error, ValueError):
        raise HTTPException(422, "Invalid WAV recording.") from None


@router.post("/v1/transcriptions", openapi_extra={
    "requestBody": {"required": True, "content": {
        "audio/wav": {"schema": {"type": "string", "format": "binary"}}
    }}
})
async def record_question(request: Request, response: Response) -> Transcript:
    """Transcribe a recorded question for the student to review before submission."""
    if request.headers.get("content-type", "").partition(";")[0].strip().lower() != "audio/wav":
        raise HTTPException(415, "Expected audio/wav.")
    # Enforce the limit even if Content-Length is missing.
    audio = bytearray()
    async for chunk in request.stream():
        if len(audio) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Recording too large.")
        audio.extend(chunk)
    validate_wav(audio)
    try:
        text = await transcribe(bytes(audio), request.app.state.settings)
    except TranscriptionUnavailable:
        raise HTTPException(503, "Transcription unavailable.") from None
    if not text:
        raise HTTPException(422, "No speech detected.")
    response.headers["Cache-Control"] = "no-store"
    return Transcript(text=text)
