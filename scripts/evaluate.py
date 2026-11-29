"""Evaluate raw dev dictation against digitised pieces."""

import argparse
import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from returns.result import Failure

from app.notation import resources, romanise
from engine.normalise import draft_phrase
from engine.parse import parse_piece
from engine.score import Occurrence, Score, score
from scripts.split_ground_truth import partition


@dataclass(frozen=True, slots=True)
class Row:
    speaker: str
    tempo: float
    noise: str
    score: Score


def summarize(rows: tuple[Row, ...]) -> str:
    n = sum(r.score.edits.reference_bols for r in rows)
    errors = sum(r.score.edits.substitutions + r.score.edits.insertions + r.score.edits.deletions for r in rows)
    return f"{len(rows)} pieces, {errors}/{n} bol edits ({errors/n:.1%} error rate)" if n else "no reference bols"


def evaluate(root: Path) -> str:
    truth = root / "data/ground_truth"
    split = json.loads((truth / "split.json").read_text(encoding="utf-8"))
    dev = split["dev"]
    if not isinstance(dev, list) or any(not isinstance(k, str) or partition(k) != "dev" for k in dev):
        raise ValueError("Invalid dev split. Run scripts/split_ground_truth.py.")
    if len(set(dev)) != len(dev) or set(dev).intersection(split["test"]):
        raise ValueError("Duplicate or overlapping split IDs.")
    loaded = resources(root / "data")
    if isinstance(loaded, Failure):
        raise ValueError(loaded.failure())  # noqa: TRY004 - parsed resource contains invalid data
    tal, lexicon, entries = loaded.unwrap()
    references = {}
    for path in sorted(truth.glob("*.json")):
        if path.name in ("EXAMPLE.json", "split.json"):
            continue
        raw = json.loads(path.read_text(encoding="utf-8"))
        if raw["id"] in dev:
            piece = parse_piece(raw, lexicon, tal)
            if isinstance(piece, Failure):
                raise ValueError(f"{path}: {piece.failure()}")
            if raw["id"] in references:
                raise ValueError(f"Duplicate piece ID in {path}")
            references[raw["id"]] = piece.unwrap()
    if set(dev) != references.keys():
        raise ValueError("Missing ground-truth pieces for the current dev split.")
    rows = []
    seen = set()
    inputs = root / "eval/dev_dictation.jsonl"
    for number, line in enumerate(inputs.read_text(encoding="utf-8").splitlines() if inputs.exists() else (), 1):
        observation = json.loads(line)
        key, text, noise = (observation[k] for k in ("id", "raw", "noise"))
        if key not in references or key in seen:
            raise ValueError(f"Line {number}: ID must be a unique dev piece.")
        if not isinstance(text, str) or noise not in ("clean", "noisy"):
            raise ValueError(f"Line {number}: expected raw text and clean/noisy condition.")
        seen.add(key)
        piece = references[key]
        draft = draft_phrase(text, tal, piece.start_matra, entries, romanise)
        # Empty insertions are measured as deletions.
        matches = () if isinstance(draft, Failure) else draft.unwrap().matches
        prediction = tuple(Occurrence(m.canonical) for m in matches)
        rows.append(Row(piece.speaker, piece.tempo_mpm, noise, score(piece, prediction)))
    results = tuple(rows)
    lines = ["# Dev dictation evaluation", "", f"Paired pieces: {len(results)} of {len(dev)}.", ""]
    if results:
        lines.append("Overall: " + summarize(results))
        for field in ("speaker", "tempo", "noise"):
            lines.extend(("", f"## By {field}", ""))
            for value in sorted({getattr(r, field) for r in results}):
                lines.append(f"- {value}: " + summarize(tuple(r for r in results if getattr(r, field) == value)))
        pairs: Counter[tuple[str, str]] = Counter()
        for row in results:
            for expected, observed, count in row.score.confusions:
                pairs[expected, observed] += count
        lines.extend(("", "## Substitutions", ""))
        lines.extend(f"- {a} → {b}: {n}" for (a, b), n in pairs.most_common())
        if not pairs:
            lines.append("None observed.")
    else:
        lines.append("Awaiting paired human dev pieces and raw dictation. Bol error rate is unavailable.")
    lines.extend(("", "## Placement", ""))
    for source in ("automatic", "confirmed"):
        placements = tuple(getattr(r.score, source) for r in results)
        recognised = sum(p.recognised for p in placements)
        placed = sum(p.placed for p in placements)
        correct = sum(p.correct for p in placements)
        coverage = f"{placed / recognised:.1%}" if recognised else "unavailable"
        accuracy = f"{correct / placed:.1%}" if placed else "unavailable"
        lines.append(f"- {source.title()}: {placed}/{recognised} recognised bols placed "
                     f"(coverage {coverage}); accuracy on placed bols {accuracy}.")
    lines.extend(("", "Proposed targets: 90% bol accuracy at slow/medium tempo, 80% at fast tempo, "
                 + "and 90% correct placement for recognised bols."))
    if set(dev) - seen:
        lines.append("\nAwaiting dictation: " + ", ".join(sorted(set(dev) - seen)))
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("dev",), required=True)
    parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        report = evaluate(root)
        output = root / "eval/report_dev.md"
        output.write_text(report, encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(error, file=sys.stderr)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
