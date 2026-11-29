"""Phase 2 trial capture and local storage."""

import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from engine.calibration import report

Method = Literal["Wispr", "Whisper"]
Nonblank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Trial(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False)
    trial_id: UUID
    method: Method
    speaker: Nonblank
    tempo: Literal["slow", "medium", "fast"]
    noise: Literal["clean", "noisy"]
    reference: Nonblank
    duration: float = Field(gt=0)
    delay: float | None = Field(default=None, ge=0)
    raw: str = ""
    corrected: str = ""

    @model_validator(mode="after")
    def validate_insertion(self) -> "Trial":
        if bool(self.raw) != (self.delay is not None):
            raise ValueError("Enter insertion delay for a result. Leave delay empty for no insertion.")
        return self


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


def calibration_router(database: Path, templates: Jinja2Templates) -> APIRouter:
    router = APIRouter()

    @router.get("/calibration", response_class=HTMLResponse)
    def page(request: Request, method: Method = "Wispr", saved: bool = False) -> HTMLResponse:
        trials = read_trials(database)
        return templates.TemplateResponse(request, "calibration.html", {
            "method": method, "trial_id": uuid4(), "saved": saved,
            "wispr": sum(t.method == "Wispr" for t in trials),
            "whisper": sum(t.method == "Whisper" for t in trials),
        })

    @router.post("/calibration", response_model=None)
    def save(trial: Annotated[Trial, Form()]) -> RedirectResponse | PlainTextResponse:
        with closing(sqlite3.connect(database)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS trials (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
            payload = trial.model_dump_json()
            db.execute("INSERT INTO trials VALUES (?, ?) ON CONFLICT(id) DO NOTHING",
                       (str(trial.trial_id), payload))
            stored, = db.execute("SELECT payload FROM trials WHERE id=?", (str(trial.trial_id),)).fetchone()
            if stored != payload:
                return PlainTextResponse("This trial was already saved. Open a new trial.", status_code=409)
        refresh_report(database)
        return RedirectResponse(f"/calibration?method={trial.method}&saved=true", status_code=303)

    @router.get("/calibration/report", response_class=PlainTextResponse)
    def live_report() -> str:
        return report(read_trials(database))

    return router
