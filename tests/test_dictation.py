from fastapi.testclient import TestClient
from returns.result import Failure, Success

from app.main import create_app
from app.whisper import RecordingError


def test_screen_and_reviewed_text() -> None:
    client = TestClient(create_app())
    assert 'for="phrase"' in client.get("/").text
    phrase = "धा,  धिन—धिन\nधा। <script>"
    page = client.post("/phrases", data={"phrase": phrase})
    assert page.status_code == 200
    assert "धा  धिन धिन\nधा &lt;script&gt;" in page.text
    assert "<script>" not in page.text
    fragment = client.post("/phrases", headers={"HX-Request": "true"}, data={"phrase": phrase})
    assert "<textarea" not in fragment.text
    assert "धा  धिन धिन\nधा &lt;script&gt;" in fragment.text


def test_blank_phrase() -> None:
    client = TestClient(create_app())
    assert "Dictate or type" in client.post("/phrases", data={"phrase": " ।!? "}).text


def test_whisper_upload() -> None:
    def fake(clip: bytes) -> Success[str]:
        assert clip == b"recording"
        return Success("“धा,धिन धिन धा॥”")

    client = TestClient(create_app(fake))
    assert client.post("/whisper", files={"audio": ("clip", b"recording")}).json() == {
        "text": "धा धिन धिन धा"
    }
    assert client.post("/whisper", files={"audio": ("clip", b"")}).status_code == 422


def test_unavailable_model_keeps_form_usable() -> None:
    client = TestClient(create_app(lambda _: Failure(RecordingError(503, "Model unavailable"))))
    response = client.post("/whisper", files={"audio": ("clip", b"recording")})
    assert response.status_code == 503
    assert response.json() == {"error": "Model unavailable"}
    assert "Submitted phrase" in client.post("/phrases", data={"phrase": "धा"}).text


def test_bol_review_after_submission() -> None:
    client = TestClient(create_app())
    for headers in ({}, {"HX-Request": "true"}):
        page = client.post("/phrases", headers=headers, data={"phrase": "धा Dhin धिन dhinn 987"})
        assert page.status_code == 200
        recognised = [part.split("</span>", 1)[0] for part in page.text.split("Recognised · ")[1:]]
        assert recognised == ["Dha", "Dhin", "Dhin"]
        assert page.text.count("? Uncertain") == 2
        assert page.text.count('class="alternative-word"') == 2
        assert 'data-canonical="Dhin" data-hindi="धिन"' in page.text
        assert "No candidate found" in page.text
    corrected = client.post("/phrases", data={"phrase": "धा Dhin धिन धिन"})
    assert "? Uncertain" not in corrected.text



def test_teentaal_notation_groups_words_and_marks_each_cycle() -> None:
    client = TestClient(create_app())
    assert '<option value="teentaal">Teentaal (16 matras)</option>' in client.get("/").text
    phrase = "धा धिन धिन धा " * 4 + "ना"
    for headers in ({}, {"HX-Request": "true"}):
        response = client.post("/phrases", headers=headers, data={"phrase": phrase, "taal_id": "teentaal"})
        assert response.status_code == 200
        assert response.text.count('class="matra-arc"') == 17
        assert response.text.count('aria-label="End of vibhag">/</span>') == 4
        assert response.text.count('aria-label="Sam">X</span>') == 2
        first, second = response.text.split('class="avartan"')[1:]
        assert first.count('class="matra-arc"') == 16
        assert second.count('class="matra-arc"') == 1
        for matra, marker in ((5, "2"), (9, "O"), (13, "3")):
            cell = first.split(f'aria-label="Matra {matra}"', 1)[1].split("</div>", 1)[0]
            assert f">{marker}</span>" in cell
        assert 'data-notated-word="16">ना</span>' in second
    assert client.post("/phrases", data={"phrase": "धा", "taal_id": "other"}).status_code == 422
