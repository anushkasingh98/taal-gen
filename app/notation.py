"""Load notation resources for dictation review."""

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
