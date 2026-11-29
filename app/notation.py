"""Load notation resources for dictation review."""

from itertools import batched, islice
from pathlib import Path

from indic_transliteration import sanscript  # type: ignore[import-untyped]
from returns.result import Result

from app.reference_io import load
from engine.normalise import Entry, index_lexicon
from engine.parse import parse_lexicon, parse_tal
from engine.types import Lexicon, Tal


def romanise(text: str) -> str:
    return str(sanscript.transliterate(text, sanscript.DEVANAGARI, sanscript.IAST))


def resources(data: Path) -> Result[tuple[Tal, Lexicon, tuple[Entry, ...]], str]:
    return load(data / "tals" / "teentaal.json", parse_tal).bind(
        lambda tal: load(data / "lexicon.json", parse_lexicon).map(
            lambda lex: (tal, lex, index_lexicon(lex, romanise))))


def notation_rows(phrase: str, tal: Tal) -> tuple[tuple[tuple[tuple[str, ...], bool, str], ...], ...]:
    """Build one row per avartan, keeping incomplete vibhags at the end."""
    rows = []
    for cycle_words in batched(phrase.split(), tal.matras):
        words = iter(cycle_words)
        groups = []
        for size, marker in zip(tal.vibhags, tal.markers, strict=True):
            group = tuple(islice(words, size))
            if not group:
                break
            groups.append((group, len(group) == size, "O" if marker == "0" else marker.upper()))
        rows.append(tuple(groups))
    return tuple(rows)
