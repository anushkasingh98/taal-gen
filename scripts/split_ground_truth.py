"""Write stable dev/test memberships for validated evaluation pieces."""

import hashlib
import json
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from returns.result import Failure

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.validate_ground_truth import validate


def partition(piece_id: str) -> str:
    digest = hashlib.sha256(piece_id.encode("utf-8")).digest()
    return "dev" if int.from_bytes(digest) % 100 < 80 else "test"


def write_split(data: Path) -> int:
    result = validate(data)
    if isinstance(result, Failure):
        print(result.failure(), file=sys.stderr)
        return 1
    split = {group: [key for key in result.unwrap() if partition(key) == group] for group in ("dev", "test")}
    path = data / "ground_truth" / "split.json"
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(existing, dict) or set(existing) != set(split):
                raise ValueError("expected dev and test lists")
            for group, keys in existing.items():
                if not isinstance(keys, list) or any(
                    not isinstance(key, str) or partition(key) != group for key in keys
                ):
                    raise ValueError(f"invalid or conflicting {group} assignments")
        except (ValueError, OSError) as error:
            print(f"{path}: {error}", file=sys.stderr)
            return 1
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as temp:
        json.dump(split, temp, ensure_ascii=False, indent=2)
        temp.write("\n")
    Path(temp.name).replace(path)
    print(f"Split saved: {len(split['dev'])} dev, {len(split['test'])} test.")
    return 0


if __name__ == "__main__":
    raise SystemExit(write_split(Path(__file__).resolve().parents[1] / "data"))
