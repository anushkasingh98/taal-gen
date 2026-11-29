import json
import shutil
from dataclasses import asdict
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st
from returns.result import Failure, Success

from engine.parse import parse_lexicon, parse_piece, parse_tal
from scripts.split_ground_truth import write_split
from scripts.validate_ground_truth import validate

DATA = Path(__file__).resolve().parents[1] / "data"


def read(root: Path, name: str) -> dict:
    return json.loads((root / name).read_text(encoding="utf-8"))


@given(start=st.integers(1, 16), tempo=st.floats(1, 400),
       bols=st.lists(st.sampled_from(("Dha", "Na", "Tirakita")), min_size=1, max_size=12))
def test_json_round_trip(start: int, tempo: float, bols: list[str]) -> None:
    cycle = parse_tal(read(DATA, "tals/teentaal.json")).unwrap()
    vocabulary = parse_lexicon(read(DATA, "lexicon.json")).unwrap()
    raw = read(DATA, "ground_truth/EXAMPLE.json")
    raw.update(start_matra=start, tempo_mpm=tempo, cells=[{"avartan": 1, "matra": start, "bols": bols}])
    piece = parse_piece(raw, vocabulary, cycle).unwrap()
    assert parse_tal(json.loads(json.dumps(asdict(cycle)))) == Success(cycle)
    assert parse_lexicon(json.loads(json.dumps(asdict(vocabulary)))) == Success(vocabulary)
    assert parse_piece(json.loads(json.dumps(asdict(piece))), vocabulary, cycle) == Success(piece)
    assert piece.cells[0].bols == tuple(bols)


def test_invalid_reference_data() -> None:
    raw = read(DATA, "tals/teentaal.json")
    assert isinstance(parse_tal({**raw, "matras": 15}), Failure)
    assert isinstance(parse_tal({**raw, "markers": []}), Failure)
    assert isinstance(parse_tal({**raw, "theka": []}), Failure)
    lex = read(DATA, "lexicon.json")
    assert isinstance(parse_lexicon({"bols": lex["bols"] * 2}), Failure)
    lex["bols"][0]["aksharas"] = True
    assert isinstance(parse_lexicon(lex), Failure)


def test_split_stability_and_validation_failures(tmp_path: Path) -> None:
    data = tmp_path / "data"
    shutil.copytree(DATA / "tals", data / "tals")
    shutil.copy(DATA / "lexicon.json", data)
    folder = data / "ground_truth"
    folder.mkdir()
    raw = read(DATA, "ground_truth/EXAMPLE.json")
    (folder / "EXAMPLE.json").write_text(json.dumps(raw))
    assert validate(data) == Success(())
    for i in range(12):
        (folder / f"{i}.json").write_text(json.dumps({**raw, "id": f"piece-{i}"}))
    assert write_split(data) == 0
    before = read(folder, "split.json")
    assert before["dev"] and before["test"]
    (folder / "new.json").write_text(json.dumps({**raw, "id": "another-piece"}))
    assert write_split(data) == 0
    after = read(folder, "split.json")
    for group in before:
        assert set(before[group]) <= set(after[group])
    raw["cells"][0]["bols"] = ["unknown-1", "unknown-2"]
    (folder / "broken.json").write_text(json.dumps(raw))
    (folder / "invalid.json").write_text("{")
    errors = validate(data).failure()
    assert all(word in errors for word in ("unknown-1", "unknown-2", "invalid.json", "broken.json"))
    assert write_split(data) == 1
    assert read(folder, "split.json") == after
