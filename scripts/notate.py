"""Print a reviewable notation draft as JSON."""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from returns.result import Failure

from app.notation import resources, romanise
from engine.normalise import draft_phrase


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phrase")
    parser.add_argument("--tal", choices=("teentaal",), default="teentaal")
    parser.add_argument("--start-matra", type=int, default=1)
    args = parser.parse_args()
    result = resources(Path(__file__).resolve().parents[1] / "data").bind(
        lambda loaded: draft_phrase(args.phrase, loaded[0], args.start_matra, loaded[2], romanise))
    if isinstance(result, Failure):
        print(result.failure(), file=sys.stderr)
        return 1
    print(json.dumps(asdict(result.unwrap()), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
