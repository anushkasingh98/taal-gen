"""Align bol occurrences by edit distance before comparing supplied positions."""

from collections import Counter
from dataclasses import dataclass
from typing import Literal

from rapidfuzz.distance import Levenshtein

from engine.types import Metrics, PieceRecord


@dataclass(frozen=True, slots=True)
class Occurrence:
    bol: str | None
    position: tuple[int, int] | None = None
    source: Literal["automatic", "confirmed"] | None = None


@dataclass(frozen=True, slots=True)
class Placement:
    recognised: int
    placed: int
    correct: int


@dataclass(frozen=True, slots=True)
class Score:
    edits: Metrics
    confusions: tuple[tuple[str, str, int], ...]
    automatic: Placement
    confirmed: Placement


def score(reference: PieceRecord, prediction: tuple[Occurrence, ...]) -> Score:
    expected = tuple((bol, (c.avartan, c.matra)) for c in reference.cells for bol in c.bols)
    names = tuple(bol for bol, _ in expected)
    actual = tuple(p.bol for p in prediction)
    # Unknown tokens have a distinct value so they cannot equal a reference bol.
    ops = Levenshtein.editops(names, actual)
    edits = Counter(op.tag for op in ops)
    confusions = Counter(
        (names[op.src_pos], prediction[op.dest_pos].bol or "<unresolved>")
        for op in ops if op.tag == "replace"
    )
    aligned = tuple(
        (expected[i + offset][1], prediction[j + offset])
        for i, j, size in ops.as_matching_blocks() for offset in range(size)
    )

    def placement(source: str) -> Placement:
        supplied = tuple((position, p.position) for position, p in aligned
                         if p.source == source and p.position is not None)
        return Placement(len(aligned), len(supplied), sum(a == b for a, b in supplied))

    return Score(Metrics(len(expected), edits["replace"], edits["insert"], edits["delete"]),
                 tuple((a, b, n) for (a, b), n in sorted(confusions.items())),
                 placement("automatic"), placement("confirmed"))
