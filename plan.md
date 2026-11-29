# TaalGen build plan (for AI coding agents)

TaalGen is a Hindi voice-first web app. A dance guru narrates bols (rhythmic syllables) over a tabla, and the app writes them as notation on the correct tal (rhythm cycle). Start with Teentaal.

**Fixed decisions (do not change):**
- Backend: Python 3.12 + FastAPI. Frontend: HTMX + Jinja2 (plus small plain JavaScript for backup microphone capture and tabla playback).
- Speech input uses the guru’s installed Wispr Flow app. Its dictation shortcut inserts text into a focused, editable TaalGen field. The guru reviews and submits the text.
- The backup is local Whisper transcription through whisper.cpp, selected explicitly by the guru. Both input methods work independently.
- Gurus dictate in Hindi. The UI is English and Hindi (the toggle is built in Phase 8).
- Functional programming style (see "Hard rules").

---

## How an agent uses this file

Give the agent this prompt for each phase (replace N):

> Read `AGENTS.md`, `plan.md` and `PROGRESS.md`. Execute **Phase N only**, in the order written. Run the phase checks. Record results in `PROGRESS.md`. Stop at the gate and list anything you need from me. Do not start the next phase.

Tasks are tagged **[AGENT]** (the agent does it) or **[HUMAN]** (only Anushka can do it: dictation trials, digitising, listening tests). If a phase needs a human input that is missing, the agent builds everything that does not depend on it, then stops and asks.

---

## Hard rules for every phase

1. **One phase at a time.** Stop at the gate. Never start the next phase.
2. **Functional core, imperative shell.**
   - `engine/` holds pure functions only. No network, files, database, subprocess, clock or randomness.
   - `app/` is the thin shell: FastAPI handlers, form input, file and database access.
3. **Immutable data.** `@dataclass(frozen=True, slots=True)`, tuples instead of lists, no mutated arguments.
4. **Pipelines.** Small functions composed with `toolz.pipe` / `compose` and `functools.partial`.
5. **Errors are values.** Return `returns.result.Result`. Only the shell turns a failure into an HTTP response or a message.
6. **Effects are injected.** Pass storage and other effects as arguments. Test the notation pipeline with text fixtures.
7. **Session state is a fold** over a tuple of events: `reduce(apply_event, initial_state, events)`.
8. **No global state.** Load config, lexicon and tals at the edge and pass them down.
9. **Types:** `mypy --strict` must pass on `engine/` and `app/`.
10. **Tests:** `pytest`, plus `hypothesis` property tests for pure functions. Unit tests never call the network. Verify desktop dictation with a human trial.
11. **Secrets:** direct dictation requires no TaalGen credentials. Keep local secrets out of version control.
12. **Never invent domain data.** Use the tal and bol data in `plan.md`. For anything else (other tals, more bols, spellings), stop and ask.
13. **If Flow behaves differently from this plan** (for example, Hindi is rejected), stop, write what you saw in `PROGRESS.md`, and ask. Offer the approved local Whisper backup when the guru chooses it. Record failures by input method.
14. **Input boundary.** Treat submitted text as a phrase. Wispr inserts text directly. Only the backup recorder sends audio to the TaalGen host. Both routes deliver editable text to the notation pipeline.
15. **Check command:** `scripts/check.sh` runs `ruff check .`, `mypy --strict engine app`, `python scripts/check_purity.py` and `pytest`. It must pass before a phase is called done.

---

## Desktop dictation

For a live trial, set up the Wispr Flow app on the guru’s laptop and configure it for Hindi. Focus TaalGen’s text area, use the configured Flow shortcut, then review the inserted text. TaalGen handles the form submission. It needs no microphone permission, MCP connection or LangChain adapter for this workflow.

[Wispr Flow setup guide](https://docs.wisprflow.ai/articles/3152211871-setup-guide)

## Reference: domain data you may use

**Teentaal** (save as `data/tals/teentaal.json`):

```json
{
  "id": "teentaal",
  "name": { "en": "Teentaal", "hi": "तीनताल" },
  "matras": 16,
  "vibhags": [4, 4, 4, 4],
  "markers": ["x", "2", "0", "3"],
  "theka": ["Dha","Dhin","Dhin","Dha","Dha","Dhin","Dhin","Dha","Dha","Tin","Tin","Ta","Ta","Dhin","Dhin","Dha"]
}
```

Sam is matra 1 (×). Khali is matra 9 (0). Tali are matras 5 and 13 (2 and 3).

**Seed bol lexicon** (starting point; Anushka must review it): Dha धा, Dhin धिन, Na ना, Tin तिन, Ta ता, Tu तू, Ge गे, Ke के, Ki कि, Ka का, Kat कत, Dhi धि, Ti ति, Tak तक, Tat तत, Thei थेई, Dhage धागे (2 syllables), Tirakita तिरकिट (4 syllables).

**Notation:** one row per avartan (full cycle), grouped by vibhag. Hold is `–`, rest is `·`. Uncertain cells have a dashed amber border and `?`.

**Targets (proposed, Anushka sets the final numbers after Phase 4):** at least 90% bol accuracy at slow and medium tempo, at least 80% at fast tempo, at least 90% correct matra placement for recognised bols. Default tempo: slow 45, medium 100, fast 200 matras per minute.

---

## Target repo layout

```
taalgen/
  AGENTS.md  plan.md  PROGRESS.md  pyproject.toml  .env.example  .gitignore
  app/        # shell: main.py, storage.py, templates/, static/
  engine/     # pure: types.py, normalise.py, repair.py, align.py, validate.py,
              #       score.py, session.py, theka.py, parse.py
  data/       # lexicon.json, tals/teentaal.json, ground_truth/, audio/ (gitignored)
  samples/    # tabla one-shots (Phase 6)
  eval/       # dictation trials, reports
  scripts/    # check.sh, check_purity.py, evaluate.py, ...
  tests/
```

---

## Phase 0: Project setup

**[AGENT]**
- Create `pyproject.toml` (Python >=3.12) with runtime deps: `fastapi`, `uvicorn[standard]`, `jinja2`, `python-multipart`, `httpx`, `websockets`, `numpy`, `scipy`, `soundfile`, `toolz`, `returns`, `pydantic`, `pydantic-settings`, `python-dotenv`, `rapidfuzz`, `tenacity`. Dev deps: `pytest`, `pytest-asyncio`, `hypothesis`, `mypy`, `ruff`. Use `uv`.
- Create the folder layout above, `.gitignore` (`.env`, `data/audio/`, `*.wav`, `*.webm`, `__pycache__`), and a comment-only `.env.example` explaining local setup.
- Write `AGENTS.md` with the hard rules, the check command and how to run the app (`uv run uvicorn app.main:app --reload`).
- Write `PROGRESS.md` with a checklist of phases 0 to 10 and a "Notes" section.
- Write `scripts/check_purity.py`: parse every file in `engine/` and fail if it imports `httpx`, `requests`, `websockets`, `aiohttp`, `sqlalchemy`, `subprocess`, `socket`, `fastapi`, `os`, `time`, `random` or `datetime`.
- Write `scripts/check.sh`.
- Add one trivial passing test.

**Gate:** `scripts/check.sh` passes. Desktop dictation is tested with the Phase 1 screen.

---

## Phase 1: Hindi dictation into TaalGen

**[AGENT]** Serve a labeled, editable Hindi text area at `GET /` with brief English instructions for focusing the field and invoking the guru’s Wispr shortcut. Submit the reviewed phrase to FastAPI as a text form. Render it escaped, preserving internal spaces, line breaks and repetitions. Give an actionable response for empty input. Test rendering, Hindi submission and empty input offline.

**[AGENT]** Add a “Record with Whisper” control beside the text field. On selection, request microphone access and record a fresh phrase. On Stop, send the clip to FastAPI. Convert it with ffmpeg to 16 kHz mono PCM16 WAV and invoke `whisper-cli` on the TaalGen host with the multilingual quantized `large-v3-turbo` model (or an existing `small` install), the seed bol vocabulary as context, and the Hindi language setting (`-l hi`). Document the one-time binary and model setup. Append the returned transcript to the current editable draft. Preserve existing edits on failure and remove temporary audio after each request. Keep Wispr usable when the model is missing. [whisper.cpp setup](https://github.com/ggml-org/whisper.cpp#quick-start)

Use a fake transcriber for offline route tests. Cover Hindi text, empty audio, and an unavailable model. Verify that recording starts only when selected and that denying microphone access preserves the draft.

**[HUMAN]** Dictate a Hindi phrase and “धा धिन धिन धा” into the focused field. Inspect the raw insertion before editing, correct it if needed, then submit. Repeat with the Whisper recorder while Wispr is closed. Record the observed script, repetitions and approximate time until insertion for each method.

**Gate:** Project checks pass and the guru confirms Hindi dictation, editing and submission through each method independently.

---

## Phase 2: Learn how Flow behaves on bols

**[HUMAN]** Collect at least 30 direct dictation trials across two speakers, slow/medium/fast tempos, clean/noisy settings and different phrase lengths. Include repeated bols. Repeat representative phrases with Whisper at each tempo. Report results separately by input method. For each trial save the input method, reference bols, exact unedited insertion, speaker, tempo, noise, phrase duration and observed insertion delay.

**[AGENT]** Summarise the trials in `eval/flow_behaviour.md`. Report script, dropped or merged repeats, punctuation, added words, latency and the effect of phrase length. Keep any corrected text separate from raw output.

**Gate:** Checks pass, the report covers at least 30 trials, and Anushka confirms the phrase length and observed quirks to address in Phase 4.

---

## Phase 3: Ground truth and lexicon

**[AGENT]**
- `engine/types.py`: frozen types `Tal`, `Bol`, `Lexicon`, `PieceRecord`, `Cell`, `Grid`, `Issue`, `Metrics`.
- `engine/parse.py`: pure functions `parse_tal(raw: dict) -> Result[Tal, str]`, `parse_lexicon(raw: dict) -> Result[Lexicon, str]`, `parse_piece(raw: dict, lexicon: Lexicon, tal: Tal) -> Result[PieceRecord, str]`.
- `data/tals/teentaal.json` from the reference above, and `data/lexicon.json` from the seed lexicon. Each entry: `canonical`, `hi`, `aksharas`, `variants` (spoken variants; leave empty if unsure).
- A piece format: `{ "id", "tal_id", "tempo_mpm", "start_matra", "speaker", "cells": [{ "avartan", "matra", "bols": ["Dha"] }] }`. Write `data/ground_truth/EXAMPLE.json` and `docs/ground_truth_format.md`.
- `scripts/validate_ground_truth.py`: validate every file in `data/ground_truth/` and list errors, including any bol not in the lexicon.
- `scripts/split_ground_truth.py`: deterministic dev/test split by hashing the piece id (80/20), written to `data/ground_truth/split.json`. Never move a piece between splits.
- Tests for parsers, including `hypothesis` round-trip tests.

**[HUMAN]** Review `data/lexicon.json` and add spoken variants. Digitise at least 100 pieces into `data/ground_truth/`, chosen to cover different bols and speeds.

**Gate:** `scripts/check.sh` passes, `validate_ground_truth.py` reports zero errors on the pieces provided, and the split file exists.

---

## Phase 4: Dictation-to-notation engine (command line)

**[AGENT]**
- Accept a dictated phrase with tal and start position. Use Unicode NFC, transliteration and fuzzy lexicon matching. Preserve repeats, retain the raw phrase and flag uncertain matches with up to two candidates. Only implement repair rules supported by Phase 2 evidence.
- Before implementing placement, agree with Anushka how the guru supplies beat boundaries or confirms a proposed grouping. Plain text alone cannot locate holds, rests or subdivisions in time. Mark unresolved positions for review.
- Validate the confirmed grid against the tal, declared start and any marked tihai. Score bol error rate, confusion pairs and placement against the reference. Report automatic placement coverage and accuracy separately from human-confirmed placement.
- Test text matching and alignment with unit and property tests. Run `scripts/evaluate.py --split dev` and write `eval/report_dev.md` by speaker, tempo and noise.

**[HUMAN]** Provide raw dictation for the dev pieces by piece ID and confirm the placement convention.

**Gate:** Checks pass and the dev report compares results with the proposed targets. Review weak areas with Anushka.

---

## Phase 5: Notation in the UI

**[AGENT]** Add tal (Teentaal), tempo, start point and title. Submit each reviewed phrase to the Phase 4 engine. Render the grid grouped by vibhag with × 2 0 3 markers, retain the original text and show uncertain cells with a dashed amber border and `?`. Use thin handlers and frozen view models. Test the form-to-grid route and known grid rendering.

**Gate:** Checks pass and Anushka dictates a two-avartan piece, reviews its placement and confirms the grid.

---

## Phase 6: Tabla accompaniment

**[AGENT]**
- `engine/theka.py`: `theka_schedule(tal: Tal, tempo_mpm: float, start_time: float, cycles: int) -> tuple[Hit, ...]` where `Hit` has `time`, `bol`, `gain`. Louder on sam, no bayan on khali. Property tests: hits are evenly spaced and equal `matras × cycles`.
- Serve `samples/` and the schedule from FastAPI.
- `app/static/tabla.js`: schedule the hits with the Web Audio API (`AudioContext.currentTime`), a tempo slider (40 to 200), and a start/stop button on the dictation screen.
- Highlight the current matra in sync with the scheduled tabla hits.
- Until real samples exist, generate placeholder click samples with a script and say so in `PROGRESS.md`.

**[HUMAN]** Record a tabla player (with written permission) playing single hits of Dha, Dhin, Tin and Ta, and a clean theka. Put the files in `samples/`. Test with wired headphones.

**Gate:** `scripts/check.sh` passes. **[HUMAN]** confirms the tabla keeps steady time from 40 to 200 matras per minute. Re-run `scripts/evaluate.py` on text dictated over the tabla and report whether accuracy held.

---

## Phase 7: Review, corrections and voice commands

**[AGENT]**
- `engine/session.py`: events (`PhraseTranscribed`, `CellCorrected`, `CommandHeard`, `PieceFinished`), `apply_event(state, event) -> state`, and a `fold`. Undo drops the last event and re-folds.
- Review screen: uncertain cells in amber, tap to choose between two candidates, show the original dictated phrase for each. Ask at most 3 clarifying questions per piece, lowest confidence first.
- Hindi voice commands from a fixed list (pause, again, undo, done, save) matched with `rapidfuzz`. Ask **[HUMAN]** for the Hindi spoken forms before coding them.
- Show clear messages for wrong cycle length and a tihai that misses sam.
- Tests for the event fold, undo, and command matching.

**Gate:** `scripts/check.sh` passes. **[HUMAN]** confirms an uncertain bol can be fixed by voice or tap in under 10 seconds.

---

## Phase 8: Storage, sharing and language

**[AGENT]**
- `app/storage.py`: SQLAlchemy + SQLite (`aiosqlite`), Alembic migrations. Store each piece as its event list and submitted text, so notation can always be rebuilt.
- Library screen, grouped by batch.
- Share link with a signed token (`itsdangerous`) and a read-only student view: tabla playback, 0.75× speed, loop one avartan.
- PDF export with `weasyprint`.
- English and Hindi UI toggle with `Babel`. Move every screen string into translation files. Ask **[HUMAN]** to review the Hindi strings.

**Gate:** `scripts/check.sh` passes. **[HUMAN]** opens a shared link on another phone in both languages.

---

## Phase 9: Validation

**[AGENT]**
- `scripts/evaluate.py --split test` writes `eval/final_report.md` (accuracy by speaker, tempo and noise, against the targets, plus time from opening the app to a saved piece).
- Provide a simple dictation checklist for sessions with Anushka, her guru and 5 test participants.

**[HUMAN]** Run the sessions. The test split is locked. Do not tune on it.

**Gate:** Report written. Anushka decides: pilot with real gurus, or fix the weakest area first.

---

## Phase 10: Hardening

**[AGENT]**
- Preserve the text draft after a failed submission and handle duplicate retries.
- If desktop dictation is unavailable, let the guru continue editing the field.
- Keep dictated text out of logs. Explain what TaalGen stores and provide a way to delete a piece.
- Add a Dockerfile and deployment notes for HTTPS.

**Gate:** Checks pass and tests cover empty input, failed submission and safe retry.

---

## Risks the agent should watch

| Risk | Where to look | Response |
| --- | --- | --- |
| Flow merges or drops repeated bols | `eval/flow_behaviour.md` | Shorter phrases, the `repair` step |
| Flow rejects or mishandles Hindi | Phase 1 | Record the issue and offer the Whisper recorder |
| Fast tempo accuracy too low | `eval/report_dev.md` | Narrow scope with Anushka |
| Flow rewrites or adds words | `eval/flow_behaviour.md` | Review lexicon matches against raw dictation |
| No word timestamps from Flow | Phase 4 | Confirm beat grouping with the guru |
| Tabla leaks into the mic | Phase 6 | Wired headphones, echo cancellation |
