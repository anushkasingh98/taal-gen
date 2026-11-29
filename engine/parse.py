from collections import Counter

from pydantic import TypeAdapter, ValidationError
from returns.result import Failure, Result, Success

from engine.types import Grid, Lexicon, PieceRecord, Tal
from engine.validate import validate_grid


def _decode[T](raw: object, model: type[T]) -> Result[T, str]:
    try:
        return Success(TypeAdapter(model).validate_python(raw))
    except ValidationError as error:
        return Failure(str(error))


def _check_tal(tal: Tal) -> Result[Tal, str]:
    if sum(tal.vibhags) != tal.matras:
        return Failure("vibhags must sum to matras")
    if len(tal.markers) != len(tal.vibhags):
        return Failure("expected one marker per vibhag")
    if len(tal.theka) != tal.matras:
        return Failure("expected one theka bol per matra")
    return Success(tal)


def parse_tal(raw: object) -> Result[Tal, str]:
    return _decode(raw, Tal).bind(_check_tal)


def _check_lexicon(lexicon: Lexicon) -> Result[Lexicon, str]:
    duplicates = sorted(name for name, n in Counter(b.canonical for b in lexicon.bols).items() if n > 1)
    if duplicates:
        return Failure(f"duplicate canonical bols: {', '.join(duplicates)}")
    return Success(lexicon)


def parse_lexicon(raw: object) -> Result[Lexicon, str]:
    return _decode(raw, Lexicon).bind(_check_lexicon)


def parse_piece(raw: object, lexicon: Lexicon, tal: Tal) -> Result[PieceRecord, str]:
    def validate(piece: PieceRecord) -> Result[PieceRecord, str]:
        errors = []
        if piece.tal_id != tal.id:
            errors.append(f"expected tal_id {tal.id!r}")
        for issue in validate_grid(Grid(tal, piece.cells), piece.start_matra):
            location = f"cell {(issue.avartan, issue.matra)}: " if issue.avartan is not None else ""
            errors.append(location + issue.message)
        known = {b.canonical for b in lexicon.bols}
        for cell in piece.cells:
            for bol in cell.bols:
                if bol not in known:
                    errors.append(f"cell {(cell.avartan, cell.matra)}: unknown bol {bol!r}")
        return Failure("\n".join(errors)) if errors else Success(piece)

    return _decode(raw, PieceRecord).bind(validate)
