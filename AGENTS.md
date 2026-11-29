# TaalGen contributor instructions

Read `plan.md` and `PROGRESS.md` before starting a phase. Work through the requested phase in order, record check results in `PROGRESS.md`, and stop at its gate. Anushka handles tasks marked **[HUMAN]**.

## Project rules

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

## Local development

Use `uv sync` to install dependencies and `scripts/check.sh` to run the checks. Start the app with `uv run uvicorn app.main:app --reload`.
