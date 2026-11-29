"""ElevenLabs batch transcription for Hindi recordings."""

from collections.abc import Callable

import httpx
from returns.result import Failure, Result, Success

from app.whisper import RecordingError


def transcribe(
    api_key: str, audio: bytes, content_type: str,
    *, post: Callable[..., httpx.Response] = httpx.post,
) -> Result[str, RecordingError]:
    media_type = content_type.split(";", 1)[0].strip().lower()
    filename = {
        "audio/webm": "phrase.webm",
        "audio/mp4": "phrase.m4a",
        "audio/ogg": "phrase.ogg",
        "audio/wav": "phrase.wav",
    }.get(media_type)
    if filename is None:
        filename, media_type = "phrase", "application/octet-stream"
    try:
        response = post(
            "https://api.elevenlabs.io/v1/speech-to-text",
            headers={"xi-api-key": api_key},
            files={"file": (filename, audio, media_type)},
            data={
                "model_id": "scribe_v3",
                "language_code": "hi",
                "no_verbatim": "false",
                "tag_audio_events": "false",
            },
            timeout=httpx.Timeout(120, connect=10),
        )
        response.raise_for_status()
        payload = response.json()
    except httpx.TimeoutException:
        return Failure(RecordingError(504, "ElevenLabs timed out. You can retry the recording."))
    except httpx.HTTPStatusError as error:
        status = error.response.status_code
        if status in (401, 403):
            return Failure(RecordingError(503, "Check the ElevenLabs API key and its Speech to Text access."))
        if status == 429:
            return Failure(RecordingError(429, "ElevenLabs rate limit reached. Try again later."))
        return Failure(RecordingError(502, "ElevenLabs could not transcribe the recording."))
    except (httpx.RequestError, ValueError):
        return Failure(RecordingError(502, "Could not get a transcript from ElevenLabs."))
    if not isinstance(payload, dict) or not isinstance(payload.get("text"), str):
        return Failure(RecordingError(502, "ElevenLabs returned an invalid transcript."))
    return Success(payload["text"])
