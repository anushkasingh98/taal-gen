"""Run from the repository root with uv run python -m scripts.summarise_flow."""

from pathlib import Path

from app.calibration import refresh_report


def main() -> None:
    directory = Path(__file__).resolve().parents[1] / "eval"
    print(refresh_report(directory / "trials.sqlite3"))


if __name__ == "__main__":
    main()
