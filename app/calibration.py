"""Phase 2 trial capture and local storage."""

import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated, Literal
from uuid import UUID, uuid4, uuid5

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from engine.calibration import report

Method = Literal["Wispr", "Whisper", "ElevenLabs"]
CalibrationMode = Literal["Wispr", "Whisper", "ElevenLabs", "Both"]
Nonblank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class TrialDetails(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False)
    trial_id: UUID
    speaker: Nonblank
    tempo: Literal["slow", "medium", "fast"]
    noise: Literal["clean", "noisy"]
    reference: Nonblank
    duration: float = Field(gt=0)


class Trial(TrialDetails):
    method: Method
    recording_id: UUID | None = None
    delay: float | None = Field(default=None, ge=0)
    raw: str = ""
    corrected: str = ""

    @model_validator(mode="after")
    def validate_insertion(self) -> "Trial":
        if bool(self.raw) != (self.delay is not None):
            raise ValueError("Enter insertion delay for a result. Leave delay empty for no insertion.")
        return self


class PairedTrial(TrialDetails):
    whisper_raw: str = ""
    whisper_delay: float | None = Field(default=None, ge=0)
    whisper_corrected: str = ""
    elevenlabs_raw: str = ""
    elevenlabs_delay: float | None = Field(default=None, ge=0)
    elevenlabs_corrected: str = ""

    @model_validator(mode="after")
    def validate_insertions(self) -> "PairedTrial":
        for raw, delay in ((self.whisper_raw, self.whisper_delay), (self.elevenlabs_raw, self.elevenlabs_delay)):
            if bool(raw) != (delay is not None):
                raise ValueError("Enter a delay only when the recorder returns text.")
        return self

    def trials(self) -> tuple[Trial, ...]:
        shared = TrialDetails.model_validate(self)
        results: tuple[tuple[Method, str, float | None, str], ...] = (
            ("Whisper", self.whisper_raw, self.whisper_delay, self.whisper_corrected),
            ("ElevenLabs", self.elevenlabs_raw, self.elevenlabs_delay, self.elevenlabs_corrected),
        )
        return tuple(
            Trial(**(shared.model_dump() | {"trial_id": uuid5(self.trial_id, method)}),
                  method=method, recording_id=self.trial_id, raw=raw, delay=delay, corrected=corrected)
            for method, raw, delay, corrected in results
        )


class TrialConflict(Exception):
    pass


def save_trials(database: Path, trials: tuple[Trial, ...]) -> None:
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS trials (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        for trial in trials:
            key = str(trial.trial_id)
            payload = trial.model_dump_json()
            db.execute("INSERT INTO trials VALUES (?, ?) ON CONFLICT(id) DO NOTHING", (key, payload))
            stored, = db.execute("SELECT payload FROM trials WHERE id=?", (key,)).fetchone()
            if Trial.model_validate_json(stored) != trial:
                raise TrialConflict
    refresh_report(database)


def read_trials(database: Path) -> tuple[Trial, ...]:
    if not database.exists():
        return ()
    with closing(sqlite3.connect(database)) as db:
        return _rows(db)


def _rows(db: sqlite3.Connection) -> tuple[Trial, ...]:
    rows = db.execute("SELECT payload FROM trials ORDER BY rowid")
    return tuple(Trial.model_validate_json(payload) for (payload,) in rows)


def refresh_report(database: Path) -> Path:
    output = database.parent / "flow_behaviour.md"
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS trials (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        snapshot = report(_rows(db))
        with NamedTemporaryFile(mode="w", dir=output.parent, encoding="utf-8", delete=False) as temp:
            temp.write(snapshot)
        Path(temp.name).replace(output)
    return output


def calibration_router(
    database: Path, templates: Jinja2Templates, *, elevenlabs_enabled: bool = False,
) -> APIRouter:
    router = APIRouter()

    @router.get("/calibration", response_class=HTMLResponse)
    def page(request: Request, method: CalibrationMode = "Wispr", saved: bool = False) -> HTMLResponse:
        trials = read_trials(database)
        return templates.TemplateResponse(request, "calibration.html", {
            "method": method, "trial_id": uuid4(), "saved": saved,
            "wispr": sum(t.method == "Wispr" for t in trials),
            "whisper": sum(t.method == "Whisper" for t in trials),
            "elevenlabs": sum(t.method == "ElevenLabs" for t in trials),
            "recorder": method == "Whisper" or (method in ("ElevenLabs", "Both") and elevenlabs_enabled),
            "endpoint": "/elevenlabs?calibration=true" if method == "ElevenLabs" else "/whisper?calibration=true",
        })

    @router.post("/calibration", response_model=None)
    def save(trial: Annotated[Trial, Form()]) -> RedirectResponse | PlainTextResponse:
        return store((trial,), trial.method)

    @router.post("/calibration/paired", response_model=None)
    def save_pair(trial: Annotated[PairedTrial, Form()]) -> RedirectResponse | PlainTextResponse:
        return store(trial.trials(), "Both")

    def store(trials: tuple[Trial, ...], method: CalibrationMode) -> RedirectResponse | PlainTextResponse:
        try:
            save_trials(database, trials)
        except TrialConflict:
            return PlainTextResponse("This trial was already saved. Open a new trial.", status_code=409)
        return RedirectResponse(f"/calibration?method={method}&saved=true", status_code=303)

    @router.get("/calibration/report", response_class=PlainTextResponse)
    def live_report() -> str:
        return report(read_trials(database))

    return router
