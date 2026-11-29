"""Prepare a local source bundle for manual deployment to Vercel or Compute Engine."""

import argparse
import shutil
from pathlib import Path

MODEL = "ggml-large-v3-turbo-q5_0.bin"
MODEL_SHA256 = "394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2"


def prepare(root: Path, output: Path, target: str, whisper: bool) -> None:
    files = [root / name for name in ("pyproject.toml", "uv.lock", ".dockerignore",
                                      "data/lexicon.json", "data/tals/teentaal.json")]
    for pattern in ("app/*.py", "engine/*.py", "app/templates/*.html", "app/static/*.js", "app/static/*.css"):
        files.extend(sorted(root.glob(pattern)))
    if target == "gcp":
        files.extend((root / "Dockerfile", root / "compose.yaml"))
    output.mkdir(parents=True, exist_ok=False)
    for source in files:
        destination = output / source.relative_to(root)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    if target == "vercel":
        recipe = (root / "Dockerfile").read_text(encoding="utf-8")
        if whisper:
            url = f"https://huggingface.co/ggerganov/whisper.cpp/resolve/main/{MODEL}"
            model_path = f"/home/taalgen/{MODEL}"
            recipe += (
                f"\nENV TAALGEN_WHISPER_MODEL={model_path}\n"
                f"RUN python -c \"from urllib.request import urlretrieve; "
                f"urlretrieve('{url}', '{model_path}')\" \\\n"
                f"    && echo '{MODEL_SHA256}  {model_path}' | sha256sum -c -\n"
            )
        (output / "Dockerfile.vercel").write_text(recipe, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=("gcp", "vercel"))
    parser.add_argument("output", type=Path, help="New directory to create")
    parser.add_argument("--with-whisper", action="store_true",
                        help="Include a verified model download in the Vercel image build")
    args = parser.parse_args()
    if args.with_whisper and args.target != "vercel":
        parser.error("On GCP the model is mounted from the VM's .models directory.")
    try:
        prepare(Path(__file__).resolve().parents[1], args.output, args.target, args.with_whisper)
    except OSError as error:
        parser.exit(1, f"Could not prepare bundle: {error}\n")
    print(f"Prepared {args.target} sources in {args.output.resolve()}")


if __name__ == "__main__":
    main()
