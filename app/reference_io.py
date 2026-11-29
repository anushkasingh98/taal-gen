import json
from collections.abc import Callable
from pathlib import Path

from returns.result import Failure, Result


def load[T](path: Path, parse: Callable[[object], Result[T, str]]) -> Result[T, str]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as error:
        return Failure(f"{path}: {error}")
    return parse(raw).alt(lambda error: f"{path}: {error}")
