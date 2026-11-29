import os
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Annotated

from dotenv import dotenv_values
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from returns.result import Failure, Result

from app.calibration import calibration_router
from app.elevenlabs import transcribe as scribe_transcribe
from app.notation import notation_rows, resources, romanise
from app.whisper import RecordingError, WhisperConfig, transcribe
from engine.normalise import Match, match_phrase
from engine.phrase import without_punctuation


def create_app(
    recognize: Callable[[bytes], Result[str, RecordingError]] | None = None,
    *, trial_database: Path | None = None,
) -> FastAPI:
    root = Path(__file__).resolve().parent
    key = os.getenv("ELEVENLABS_API_KEY")
    if key is None:
        key = dotenv_values(root.parent / ".env").get("ELEVENLABS_API_KEY")
    elevenlabs_key = (key or "").strip()
    notation = resources(root.parent / "data")
    hindi_names = notation.map(lambda data: {bol.canonical: bol.hi for bol in data[1].bols}).value_or({})
    taal = notation.map(lambda data: data[0]).value_or(None)
    page_options = {"taal": taal, "elevenlabs_enabled": bool(elevenlabs_key)}
    model_directory = root.parent / ".models"
    default_model = model_directory / "ggml-large-v3-turbo-q5_0.bin"
    if not default_model.is_file():
        default_model = model_directory / "ggml-small.bin"
    model = Path(os.environ.get("TAALGEN_WHISPER_MODEL", str(default_model))).expanduser()
    recognize_audio = recognize or partial(transcribe, WhisperConfig(model))
    templates = Jinja2Templates(directory=root / "templates")
    application = FastAPI(title="TaalGen")
    application.include_router(calibration_router(
        trial_database or root.parent / "eval" / "trials.sqlite3", templates,
        elevenlabs_enabled=bool(elevenlabs_key),
    ))
    application.mount("/static", StaticFiles(directory=root / "static"), name="static")

    @application.get("/", response_class=HTMLResponse)
    def index(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(request, "index.html", {"phrase": "", **page_options})

    @application.post("/phrases", response_class=HTMLResponse)
    def submit(
        request: Request, phrase: Annotated[str, Form()] = "",
        taal_id: Annotated[str | None, Form()] = None,
    ) -> HTMLResponse:
        if taal is not None and taal_id not in (None, taal.id):
            raise HTTPException(422, "Choose an available Taal.")
        phrase = without_punctuation(phrase)
        if isinstance(notation, Failure):
            matches: tuple[Match, ...] = ()
            review_error = "Could not load the bol lexicon. Check the reference data and restart TaalGen."
        else:
            review = match_phrase(phrase, notation.unwrap()[2], romanise)
            matches = review.value_or(())
            review_error = ""
        fragment = request.headers.get("HX-Request") == "true"
        return templates.TemplateResponse(
            request, "receipt.html" if fragment else "index.html",
            {"submitted": True, "phrase": phrase, "empty": not phrase.strip(),
             "matches": matches, "hindi_names": hindi_names, "review_error": review_error,
             "rows": notation_rows(phrase, taal) if taal else (), **page_options},
        )

    @application.post("/whisper")
    def whisper(audio: Annotated[UploadFile, File()], calibration: bool = False) -> JSONResponse:
        return transcribe_upload(audio, recognize_audio, calibration=calibration)

    @application.post("/elevenlabs")
    def elevenlabs(audio: Annotated[UploadFile, File()], calibration: bool = False) -> JSONResponse:
        if not elevenlabs_key:
            return JSONResponse({"error": "Set ELEVENLABS_API_KEY on the TaalGen server."}, status_code=503)
        recognize_scribe = partial(
            scribe_transcribe, elevenlabs_key, content_type=audio.content_type or "application/octet-stream",
        )
        return transcribe_upload(audio, recognize_scribe, calibration=calibration)

    return application


def transcribe_upload(
    audio: UploadFile, recognize: Callable[[bytes], Result[str, RecordingError]],
    *, calibration: bool = False,
) -> JSONResponse:
    limit = 12 * 1024 * 1024
    clip = audio.file.read(limit + 1)
    if not clip:
        return JSONResponse({"error": "Record a phrase before stopping."}, status_code=422)
    if len(clip) > limit:
        return JSONResponse({"error": "Recording too large. Try a shorter phrase."}, status_code=413)
    result = recognize(clip)
    if isinstance(result, Failure):
        error = result.failure()
        return JSONResponse({"error": error.message}, status_code=error.status)
    if calibration:
        return JSONResponse({"text": result.unwrap()})
    phrase = without_punctuation(result.unwrap()).strip()
    if not phrase:
        return JSONResponse({"error": "No words recognized. Try recording again."}, status_code=422)
    return JSONResponse({"text": phrase})


app = create_app()
