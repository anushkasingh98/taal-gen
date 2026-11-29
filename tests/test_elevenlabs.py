from functools import partial

import httpx
from fastapi.testclient import TestClient

from app import main
from app.elevenlabs import transcribe


def test_elevenlabs_recorder_and_hindi_transcript(monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-key")

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url == "https://api.elevenlabs.io/v1/speech-to-text"
        assert request.headers["xi-api-key"] == "test-key"
        for value in (b'scribe_v3', b'name="language_code"\r\n\r\nhi', b'phrase.webm', b'fictional audio'):
            assert value in request.content
        return httpx.Response(200, json={"text": "धा, धिन धिन धा।"})

    with httpx.Client(transport=httpx.MockTransport(respond)) as provider:
        monkeypatch.setattr(main, "scribe_transcribe", partial(transcribe, post=provider.post))
        client = TestClient(main.create_app())
        home = client.get("/").text
        assert "Record with ElevenLabs" in home
        assert "Record with Whisper" in home
        assert "Wispr Flow" in home
        assert "test-key" not in home
        result = client.post("/elevenlabs", files={"audio": ("clip.webm", b"fictional audio", "audio/webm")})
        assert result.json() == {"text": "धा धिन धिन धा"}
        assert client.post("/elevenlabs", files={"audio": ("empty.webm", b"")}).status_code == 422


def test_elevenlabs_without_key(monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "")
    client = TestClient(main.create_app())
    assert "Record with ElevenLabs" not in client.get("/").text
    response = client.post("/elevenlabs", files={"audio": ("clip.webm", b"fictional audio")})
    assert response.status_code == 503
