import json
import shutil
import unicodedata
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st
from returns.result import Failure

from app.notation import resources, romanise
from engine.normalise import draft_phrase
from engine.parse import parse_piece
from engine.score import Occurrence, score
from engine.types import Grid
from engine.validate import validate_grid
from scripts.evaluate import evaluate
from scripts.split_ground_truth import partition

DATA = Path(__file__).resolve().parents[1] / "data"
TAL, LEX, ENTRIES = resources(DATA).unwrap()
EXAMPLE = json.loads((DATA / "ground_truth/EXAMPLE.json").read_text())
PIECE = parse_piece(EXAMPLE, LEX, TAL).unwrap()


@given(st.lists(st.sampled_from(LEX.bols), min_size=1, max_size=20), st.integers(1, 16))
def test_match_occurrences(bols, start):
    raw = "। ".join(unicodedata.normalize("NFD", romanise(b.hi)) if i % 2 else b.hi for i, b in enumerate(bols))
    draft = draft_phrase(raw, TAL, start, ENTRIES, romanise).unwrap()
    assert tuple(m.canonical for m in draft.matches) == tuple(b.canonical for b in bols)
    assert (draft.raw, draft.start_matra, draft.placement) == (raw, start, "unresolved")


def test_uncertainty_and_invalid_input():
    matches = draft_phrase("dhinn DHIN धिन", TAL, 9, ENTRIES, romanise).unwrap().matches
    assert matches[0].canonical is None
    assert "Dhin" in matches[0].candidates
    assert len(matches[0].candidates) <= 2
    assert matches[1].canonical == matches[2].canonical == "Dhin"
    assert isinstance(draft_phrase("।", TAL, 1, ENTRIES, romanise), Failure)
    assert isinstance(draft_phrase("धा", TAL, 17, ENTRIES, romanise), Failure)


@given(st.lists(st.sampled_from(("Dha", "Dhin", "Ta")), min_size=1, max_size=16))
def test_identity_alignment(bols):
    cells = [{"avartan": 1, "matra": i, "bols": [b]} for i, b in enumerate(bols, 1)]
    piece = parse_piece({**EXAMPLE, "cells": cells}, LEX, TAL).unwrap()
    predictions = tuple(Occurrence(b, (1, i), "confirmed") for i, b in enumerate(bols, 1))
    measured = score(piece, predictions)
    assert measured.confirmed.correct == measured.confirmed.recognised == len(bols)
    assert measured.automatic.placed == 0
    assert measured.edits.substitutions == measured.edits.deletions == measured.edits.insertions == 0


def test_confusions_and_marked_landing():
    measured = score(PIECE, tuple(Occurrence(b) for b in ("Ta", *TAL.theka[1:], "Dha")))
    assert measured.edits.substitutions == measured.edits.insertions == 1
    assert measured.confusions == (("Dha", "Ta", 1),)
    assert score(PIECE, ()).edits.deletions == 16
    grid = Grid(TAL, PIECE.cells)
    assert validate_grid(grid, 1, (1, 1)) == ()
    assert validate_grid(grid, 2)
    assert validate_grid(grid, 1, (1, 2))
    assert validate_grid(grid, 1, (2, 1))


def test_dev_report_uses_only_paired_pieces(tmp_path):
    shutil.copytree(DATA, tmp_path / "data")
    (tmp_path / "eval").mkdir()
    folder = tmp_path / "data/ground_truth"
    key = next(str(n) for n in range(100) if partition(str(n)) == "dev")
    (folder / "split.json").write_text(json.dumps({"dev": [key], "test": []}))
    (folder / "fixture.json").write_text(json.dumps({**EXAMPLE, "id": key}))
    assert "Paired pieces: 0 of 1" in evaluate(tmp_path)
    inputs = tmp_path / "eval/dev_dictation.jsonl"
    inputs.write_text(json.dumps({"id": key, "raw": " ".join(TAL.theka), "noise": "clean"}))
    report = evaluate(tmp_path)
    assert "0/16 bol edits" in report
    assert "0/16 recognised bols placed" in report
    inputs.write_text(json.dumps({"id": key, "raw": "", "noise": "clean"}))
    assert "16/16 bol edits" in evaluate(tmp_path)
