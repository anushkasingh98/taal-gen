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
