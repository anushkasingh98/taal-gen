from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from returns.result import Success

from app.calibration import read_trials
from app.main import create_app


def test_raw_capture_and_report(tmp_path: Path) -> None:
    db = tmp_path / "trials.sqlite3"
    client = TestClient(create_app(lambda _: Success("धा, धिन धा!"), trial_database=db))
    assert "0 of 30" in client.get("/calibration").text
    clip = {"audio": ("clip", b"recording")}
    assert client.post("/whisper?calibration=true", files=clip).json()["text"] == "धा, धिन धा!"
    assert client.post("/whisper", files=clip).json()["text"] == "धा धिन धा"
    trial = {
        "trial_id": str(uuid4()), "method": "Wispr", "speaker": "A", "tempo": "slow",
        "noise": "clean", "reference": "धा धिन धिन धा", "raw": "धा, धिन धा!",
        "corrected": "धा धिन धिन धा", "duration": "4.5", "delay": "0.75",
    }
    for _ in range(2):
        assert "1 of 30" in client.post("/calibration", data=trial).text
    saved, = read_trials(db)
    assert saved.raw == trial["raw"]
    assert saved.corrected == trial["corrected"]
    assert client.post("/calibration", data={**trial, "raw": "other"}).status_code == 409
    text = client.get("/calibration/report").text
    assert "Deleted tokens in reference repeat runs: 1" in text
    assert "DEVANAGARI (1)" in text
    assert "0.75 s" in text
    assert client.post("/calibration", data={**trial, "duration": "-1"}).status_code == 422
    empty = {**trial, "trial_id": str(uuid4()), "raw": "", "delay": ""}
    assert client.post("/calibration", data=empty).status_code == 200
    assert "No insertion in 1" in client.get("/calibration/report").text


def test_elevenlabs_raw_trial_and_comparison(tmp_path, monkeypatch):
    from app import main

    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-key")
    raw = "धा, धिन धिन धा।"
    monkeypatch.setattr(main, "scribe_transcribe", lambda *_args, **_kwargs: Success(raw))
    database = tmp_path / "trials.sqlite3"
    client = TestClient(create_app(trial_database=database))
    page = client.get("/calibration?method=ElevenLabs")
    assert 'data-endpoint="/elevenlabs?calibration=true"' in page.text
    assert "test-key" not in page.text
    audio = {"audio": ("phrase.webm", b"recording", "audio/webm")}
    assert client.post("/elevenlabs?calibration=true", files=audio).json() == {"text": raw}
    assert client.post("/elevenlabs", files=audio).json() == {"text": "धा धिन धिन धा"}

    for method, heard in (("Wispr", "धा धिन धा"), ("Whisper", "धा धिनधिन धा"), ("ElevenLabs", raw)):
        response = client.post("/calibration", data={
            "trial_id": str(uuid4()), "method": method, "speaker": "A", "tempo": "slow",
            "noise": "clean", "reference": "धा धिन धिन धा", "raw": heard,
            "corrected": "धा धिन धिन धा", "duration": "2.5", "delay": "0.75",
        })
        assert response.status_code == 200
        assert "Trial saved" in response.text

    assert read_trials(database)[-1].raw == raw
    report = client.get("/calibration/report").text
    assert "Matched ElevenLabs tempos: slow" in report
    assert "Possible joined repeats (exact concatenations): 1" in report
    scribe_report = report.split("## ElevenLabs Scribe v3", 1)[1]
    assert "Exact phrases: 1/1. Bol error rate: 0.0%" in scribe_report
    assert "Deleted tokens in reference repeat runs: 0" in scribe_report
    assert "Punctuation: , (1), । (1)" in scribe_report
    assert (tmp_path / "flow_behaviour.md").read_text(encoding="utf-8") == report


def test_save_shared_recording(tmp_path, monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-key")
    db = tmp_path / "trials.sqlite3"
    client = TestClient(create_app(trial_database=db))
    page = client.get("/calibration?method=Both")
    assert "Record once" in page.text
    assert 'data-result-endpoint="/whisper?calibration=true"' in page.text
    assert 'data-result-endpoint="/elevenlabs?calibration=true"' in page.text
    assert "data-result-endpoint" not in client.get("/calibration?method=Wispr").text
    trial = {
        "trial_id": str(uuid4()), "speaker": "A", "tempo": "slow", "noise": "clean",
        "reference": "धा धिन धिन धा", "duration": "4.5",
        "whisper_raw": "धा धिन धा", "whisper_delay": "2",
        "elevenlabs_raw": "धा, धिन धिन धा।", "elevenlabs_delay": "0.8",
    }
    assert client.post("/calibration/paired", data={**trial, "elevenlabs_delay": ""}).status_code == 422
    assert read_trials(db) == ()
    for _ in range(2):
        assert "Both trials saved" in client.post("/calibration/paired", data=trial).text
    whisper, scribe = read_trials(db)
    assert (whisper.method, scribe.method) == ("Whisper", "ElevenLabs")
    assert whisper.recording_id == scribe.recording_id
    assert str(whisper.recording_id) == trial["trial_id"]
    assert whisper.duration == scribe.duration == 4.5
    assert scribe.raw == trial["elevenlabs_raw"]
    assert client.post("/calibration/paired", data={**trial, "elevenlabs_raw": "other"}).status_code == 409
    assert read_trials(db) == (whisper, scribe)
