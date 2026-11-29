# Calibrate Hindi bol transcription

Calibration compares how Wispr Flow, local Whisper, and ElevenLabs Scribe v3 transcribe the same Kathak phrases. The report measures how often each method preserves the spoken bols and their repetitions, and how long it takes for text to appear.

## Set up the three input methods

Start TaalGen using the [local setup instructions](../README.md#run-locally). Open **Calibration trials** from the dictation screen, then select an input method.

| Method | What you need | How text gets into the trial |
| --- | --- | --- |
| Wispr Flow | The Wispr desktop app set to Hindi | Focus **Unedited insertion**, use your Wispr shortcut, and dictate. Enter the phrase duration and insertion delay yourself. |
| Local Whisper | ffmpeg, whisper.cpp, and a [local model](../README.md#local-whisper-backup) | Select **Record with Whisper**, allow microphone access, dictate, and select **Stop recording**. TaalGen fills in the transcript and both timings. |
| ElevenLabs Scribe v3 | A Speech to Text key set as `ELEVENLABS_API_KEY` in the server’s gitignored `.env`, followed by a server restart | Select **Record with ElevenLabs**, allow microphone access, dictate, and select **Stop recording**. TaalGen sends that clip to ElevenLabs and fills in the transcript and timings. |

For Wispr, estimate how long you spoke and how long it took from releasing the shortcut until the text appeared. For Whisper and ElevenLabs, the browser measures how long the recorder ran and the time from sending the upload until the transcript is ready to insert. The latter includes upload and processing time.

## Run a matched comparison

1. Open a **Wispr trial** and enter a speaker ID such as `A`, a tempo, and a clean or noisy setting.
2. In **Reference bols (Devanagari)**, enter the phrase you intend to speak, such as `धा धिन धिन धा`. Dictate that phrase and keep the exact output in **Unedited insertion**, including punctuation.
3. If you want to record what you would have fixed, enter it in **Correction (optional)**. Enter the timings and select **Save trial**. If an attempt produced no text, enter the duration and leave both the raw transcript and delay blank.
4. Open **Whisper + ElevenLabs (same clip)** and enter the same speaker ID, reference, tempo, and setting. Select **Record once**, speak, and stop. Both providers process the same clip. Check the raw results and timings side by side, then select **Save both trials**. TaalGen saves two provider results with a shared recording ID and duration.
5. If one transcription fails, **Retry last recording** retries only the failed provider using the same clip. You can also save the results as shown. A provider without a transcript is counted as an attempt with no insertion.

The standalone Whisper and ElevenLabs forms are also available for single-provider trials. Wispr has its own form because its desktop shortcut inserts text directly.

For the Phase 2 collection, aim for 30 Wispr trials across two speakers, slow, medium, and fast tempos, and clean and noisy settings. Vary phrase length, for example around 2, 5, and 10 seconds. Include repeated bols and repeat representative trials at each tempo with both recording methods. For an initial comparison, one matched phrase across all three methods is enough to see how the report works.

## Read the results

Select **View live report** after saving. Each method has its own section. The report compares the reference against **Unedited insertion** and uses the original punctuation to tally punctuation separately.

| Metric | How to read it |
| --- | --- |
| Exact phrases | The entire sequence of tokens matches after Unicode normalization, punctuation removal, and case folding. Repeated bols must appear in order. |
| Bol error rate | Token insertions, deletions, and substitutions divided by the total number of reference bols. Extra output can push the rate above 100%. |
| Deleted tokens in reference repeat runs | An alignment counted a missing token from adjacent identical reference bols. For `धा धिन धिन धा` → `धा धिन धा`, the count is one. |
| Possible joined repeats | An output token exactly concatenates two adjacent identical reference bols, as in `धिनधिन`. Check the raw text to confirm what happened. |
| Median insertion delay | The middle delay among trials that produced text. The report also counts attempts with no insertion and shows results by tempo and duration. |
| Matched tempos | A Whisper or ElevenLabs trial shares a speaker ID, tempo, setting, and normalized reference phrase with a Wispr trial. Each method’s totals still include all of its saved trials. |

Use Devanagari consistently in the reference. Roman and Devanagari spellings count as different tokens, and the report records which script appeared. Compare methods on similar sets of trials before deciding which phrase length and repeat errors to prioritize.

## Where trial data goes

TaalGen saves the reference, raw transcript, optional correction, speaker ID, tempo, setting, and timings in `eval/trials.sqlite3` when you select **Save trial**. The local recorder processes audio temporarily. The ElevenLabs recorder sends the clip to the provider for transcription. Calibration stores text and timing data in SQLite.

Each save updates the browser report and refreshes `eval/flow_behaviour.md`. To regenerate the Markdown report from local trials, run this from the repository root:

```sh
uv run python -m scripts.summarise_flow
```
