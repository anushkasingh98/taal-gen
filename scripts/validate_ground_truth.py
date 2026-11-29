"""Validate project reference files and all digitised pieces."""

import sys
from pathlib import Path

from returns.result import Failure, Result, Success

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.reference_io import load
from engine.parse import parse_lexicon, parse_piece, parse_tal


def validate(data: Path) -> Result[tuple[str, ...], str]:
    lexicon = load(data / "lexicon.json", parse_lexicon)
    tal = load(data / "tals" / "teentaal.json", parse_tal)
    errors = [result.failure() for result in (lexicon, tal) if isinstance(result, Failure)]
    if errors:
        return Failure("\n".join(errors))
    vocabulary = lexicon.unwrap()
    cycle = tal.unwrap()
    unknown = set(cycle.theka) - {b.canonical for b in vocabulary.bols}
    if unknown:
        errors.append(f"{cycle.id} theka contains unknown bols: {sorted(unknown)}")

    ids: dict[str, Path] = {}
    directory = data / "ground_truth"
    if not directory.is_dir():
        return Failure(f"missing directory: {directory}")
    for path in sorted(directory.glob("*.json")):
        if path.name == "split.json":
            continue
        result = load(path, lambda raw: parse_piece(raw, vocabulary, cycle))
        if isinstance(result, Failure):
            errors.append(result.failure())
            continue
        piece_id = result.unwrap().id
        if piece_id in ids:
            errors.append(f"{path}: duplicate piece id {piece_id!r}, also in {ids[piece_id]}")
        ids[piece_id] = path
    if errors:
        return Failure("\n".join(errors))
    return Success(tuple(sorted(key for key, path in ids.items() if path.name != "EXAMPLE.json")))


def main() -> int:
    result = validate(Path(__file__).resolve().parents[1] / "data")
    if isinstance(result, Failure):
        print(result.failure(), file=sys.stderr)
        return 1
    print(f"0 validation errors. {len(result.unwrap())} evaluation pieces (example excluded).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
