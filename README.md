# TaalGen

TaalGen lets a Kathak dancer dictate Hindi bols, review the phrase, and compare Wispr Flow with local Whisper in calibration trials.

## Run locally

1. Open a terminal in the repository root (the folder containing `pyproject.toml`). On macOS, install uv with `brew install uv` if needed.
2. Install the locked dependencies and start the development server using Python 3.12.

   ```sh
   uv sync --locked --python 3.12
   uv run uvicorn app.main:app --reload
   ```

3. Open [TaalGen on localhost](http://127.0.0.1:8000/). You can type a phrase immediately. For direct dictation, set the Wispr Flow desktop app to Hindi and use its shortcut in the **Hindi phrase** field. TaalGen requires no API key.
4. Keep the terminal open while using the app. Press Ctrl+C to stop it. On subsequent runs, start it again with the `uv run uvicorn` command above.

## Run automated tests

From the repository root, run the full project checks. These run independently of the development server, microphone and Whisper model.

```sh
./scripts/check.sh
```

A successful run exits with status 0 after Ruff, strict mypy, the engine purity check and pytest. To run only the tests, or just the calibration tests while developing, use either command below.

```sh
uv run python -m pytest
uv run python -m pytest tests/test_calibration.py
```

## Local Whisper backup

Install ffmpeg and whisper.cpp on the machine running TaalGen. On macOS with Homebrew:

```sh
brew install ffmpeg whisper-cpp
mkdir -p .models
curl -fL https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin -o .models/ggml-large-v3-turbo-q5_0.bin.part && mv .models/ggml-large-v3-turbo-q5_0.bin.part .models/ggml-large-v3-turbo-q5_0.bin
```

The download is the quantized multilingual large-v3-turbo model (about 550 MiB). Existing installations with only the small model still work. The decoder uses the project’s Hindi bol vocabulary as context. To use a copy elsewhere, set the environment variable `TAALGEN_WHISPER_MODEL` to its path before starting the server. Both command-line programs must be on PATH.

Select **Record with Whisper**, allow microphone access, speak, then select **Stop recording**. The browser sends the clip to this TaalGen server, which runs Whisper in Hindi and removes the temporary audio. If transcription fails, select **Retry last recording** while the page stays open to send the same clip again. The transcript is appended to your current draft for review. Browser microphone capture requires localhost or HTTPS. Direct Wispr dictation can be used independently.

## Test dictation in the browser

1. **Wispr Flow.** Focus **Hindi phrase** and dictate “धा धिन धिन धा” with the Wispr shortcut. Check the Devanagari spelling, whether both instances of “धिन” survived, and how long insertion took. Edit the phrase and select **Submit phrase**. The reviewed text should appear under **Submitted phrase**, with punctuation removed and repetitions preserved.
2. **Local Whisper.** After completing the backup setup above, close Wispr and repeat the same trial using **Record with Whisper**. After you stop, check that the transcript is appended to the editable draft. Correct and submit it.
3. Repeat with a Hindi sentence. Record what each method actually inserted and the approximate delay in `PROGRESS.md`. Regular dictation submissions are displayed on the page. Use the calibration form below to save a trial.

## Phase 2 calibration

See the [calibration guide](docs/calibration.md) for a matched three-method trial and an explanation of the report.

Open **Calibration trials** from the dictation page. Collect 30 Wispr trials across two speakers, all three tempos, clean and noisy settings, and varied phrase lengths. For example, each speaker can dictate five phrases at each tempo. Include repeats and vary phrase lengths around 2, 5 and 10 seconds. Repeat representative trials through Whisper and ElevenLabs at each tempo using the same reference, speaker and conditions.

Use one form per attempt. For Wispr, measure the spoken duration and the time from releasing the shortcut until the text appears. For Whisper and ElevenLabs, the recorder fills the timings. The live report shows exact phrase matches, bol error rate, and dropped or possibly joined repeats for each method. Leave the original insertion intact, including punctuation. Enter any edits in **Correction**. For an attempt with no insertion, leave the raw output and delay empty and enter the observed phrase duration.

Trials are stored on the TaalGen host in `eval/trials.sqlite3`. Each save updates **View live report** and `eval/flow_behaviour.md`. To regenerate the Markdown file, run `uv run python -m scripts.summarise_flow`. Once collection is complete, review the report and confirm the preferred phrase length and the transcription quirks to handle in Phase 4.

## Phase 3 reference pieces

Use the [ground-truth format guide](docs/ground_truth_format.md) and [worked Teentaal example](data/ground_truth/EXAMPLE.json) to digitise pieces. Run `uv run python scripts/validate_ground_truth.py` after adding or editing pieces, then `uv run python scripts/split_ground_truth.py` to refresh the dev/test lists.

## Phase 4 command-line draft

From the repository root, try a phrase with mixed Hindi and Roman spelling:

```sh
uv run python scripts/notate.py --tal teentaal --start-matra 9 'धा dhā DHIN धिन, भा!'
```

The JSON draft retains the original phrase and each bol occurrence. Exact lexicon entries, their transliterations and reviewed aliases resolve to canonical names. Ambiguous or fuzzy matches keep a null canonical value and up to two suggestions. Beat placement stays unresolved until a grouping convention is agreed.

Run the dev evaluator with:

```sh
uv run python scripts/evaluate.py --split dev
```

The evaluator writes `eval/report_dev.md`. When real dev pieces exist, supply one JSON object per line in `eval/dev_dictation.jsonl`. Each object needs the dev piece’s `id`, its unedited `raw` phrase, and `noise` set to `clean` or `noisy`. Speaker and tempo come from the paired ground truth. A missing observation is reported as pending. An observed empty transcript counts as deletions. Bol error rate is total insertions, deletions and substitutions divided by the reference bol count. Placement coverage uses recognised aligned bols as the denominator, and placement accuracy uses the subset with supplied positions.

## Docker Compose deployment

Run `docker compose up --build --detach --wait` from the repository root and open [TaalGen on port 8080](http://127.0.0.1:8080/). The [deployment guide](docs/deployment.md) covers model setup, persistent calibration data, and a private Google Compute Engine deployment with microphone access through an SSH tunnel.

For a Vercel preview or production release, follow the [manual Vercel deployment guide](docs/vercel.md). Prepare a local bundle for either platform with `python3 scripts/prepare_deployment.py --help`.

## ElevenLabs recording

Add `ELEVENLABS_API_KEY=your_key_here` to the existing gitignored `.env` beside `pyproject.toml`. Use an ElevenLabs key with Speech to Text access. You can also set the same variable in the server environment. Restart TaalGen and reload the page to see **Record with ElevenLabs**.

Select that button and stop after a short Hindi phrase. TaalGen sends the clip to ElevenLabs Scribe v3 and appends the resulting text to the draft for Bol review. ElevenLabs processes the audio remotely and charges against your account. Use the Wispr shortcut or **Record with Whisper** to choose either of the other input methods.
