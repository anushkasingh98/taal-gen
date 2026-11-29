"""Immutable notation and reference-data records."""

from dataclasses import dataclass
from typing import Annotated

from pydantic import Field, StrictInt, StringConstraints

Text = Annotated[str, StringConstraints(strict=True, min_length=1, pattern=r"\S")]
PositiveInt = Annotated[StrictInt, Field(gt=0)]


@dataclass(frozen=True, slots=True)
class TalName:
    en: Text
    hi: Text


@dataclass(frozen=True, slots=True)
class Tal:
    id: Text
    name: TalName
    matras: PositiveInt
    vibhags: tuple[PositiveInt, ...]
    markers: tuple[Text, ...]
    theka: tuple[Text, ...]


@dataclass(frozen=True, slots=True)
class Bol:
    canonical: Text
    hi: Text
    aksharas: PositiveInt
    variants: tuple[Text, ...]


@dataclass(frozen=True, slots=True)
class Lexicon:
    bols: Annotated[tuple[Bol, ...], Field(min_length=1)]


@dataclass(frozen=True, slots=True)
class Cell:
    avartan: PositiveInt
    matra: PositiveInt
    bols: tuple[Text, ...]


@dataclass(frozen=True, slots=True)
class PieceRecord:
    id: Text
    tal_id: Text
    tempo_mpm: Annotated[float, Field(strict=True, gt=0, allow_inf_nan=False)]
    start_matra: PositiveInt
    speaker: Text
    cells: Annotated[tuple[Cell, ...], Field(min_length=1)]


@dataclass(frozen=True, slots=True)
class Grid:
    tal: Tal
    cells: tuple[Cell, ...]


@dataclass(frozen=True, slots=True)
class Issue:
    message: str
    avartan: int | None = None
    matra: int | None = None


@dataclass(frozen=True, slots=True)
class Metrics:
    reference_bols: int
    substitutions: int
    insertions: int
    deletions: int
