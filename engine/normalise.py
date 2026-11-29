"""Recognise lexicon entries without inferring beat boundaries."""

import unicodedata
from collections.abc import Callable
from dataclasses import dataclass

from rapidfuzz.fuzz import ratio
from returns.result import Failure, Result, Success

from engine.phrase import without_punctuation
from engine.types import Lexicon, Tal


@dataclass(frozen=True, slots=True)
class Match:
    text: str
    canonical: str | None
    candidates: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Draft:
    raw: str
    tal_id: str
    start_matra: int
    matches: tuple[Match, ...]
    placement: str = "unresolved"


def key(text: str) -> str:
    return unicodedata.normalize("NFC", text.casefold())


@dataclass(frozen=True, slots=True)
class Entry:
    canonical: str
    forms: frozenset[str]


def index_lexicon(lexicon: Lexicon, romanise: Callable[[str], str]) -> tuple[Entry, ...]:
    return tuple(Entry(b.canonical, frozenset(
        key(form) for spelling in (b.hi, b.canonical, *b.variants)
        for form in (spelling, romanise(spelling))
    )) for b in lexicon.bols)


def match_token(token: str, entries: tuple[Entry, ...], romanise: Callable[[str], str]) -> Match:
    forms = {key(token), key(romanise(key(token)))}
    exact = tuple(entry.canonical for entry in entries if forms & entry.forms)
    if len(exact) == 1:
        return Match(token, exact[0], ())
    if exact:
        return Match(token, None, exact[:2])
    # A fuzzy score ranks review suggestions only. It never commits a spelling.
    scores = sorted(
        ((max(ratio(a, b) for a in forms for b in entry.forms), entry.canonical)
         for entry in entries), key=lambda item: -item[0],
    )
    return Match(token, None, tuple(name for score, name in scores[:2] if score > 0))


def match_phrase(raw: str, entries: tuple[Entry, ...],
                 romanise: Callable[[str], str]) -> Result[tuple[Match, ...], str]:
    tokens = without_punctuation(unicodedata.normalize("NFC", raw)).split()
    if not tokens:
        return Failure("Enter at least one bol.")
    return Success(tuple(match_token(token, entries, romanise) for token in tokens))


def draft_phrase(raw: str, tal: Tal, start_matra: int, entries: tuple[Entry, ...],
                 romanise: Callable[[str], str]) -> Result[Draft, str]:
    if not 1 <= start_matra <= tal.matras:
        return Failure(f"start_matra must be between 1 and {tal.matras}")
    return match_phrase(raw, entries, romanise).map(
        lambda matches: Draft(raw, tal.id, start_matra, matches))
