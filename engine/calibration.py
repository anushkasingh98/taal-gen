"""Descriptive statistics for human dictation trials."""

import itertools
import unicodedata
from collections import Counter
from statistics import median
from typing import Protocol

from rapidfuzz.distance import Levenshtein

from engine.phrase import without_punctuation


class Observation(Protocol):
    @property
    def method(self) -> str: ...
    @property
    def reference(self) -> str: ...
    @property
    def raw(self) -> str: ...
    @property
    def duration(self) -> float: ...
    @property
    def delay(self) -> float | None: ...
    @property
    def tempo(self) -> str: ...
    @property
    def speaker(self) -> str: ...
    @property
    def noise(self) -> str: ...


def tokens(text: str) -> tuple[str, ...]:
    return tuple(without_punctuation(unicodedata.normalize("NFC", text)).casefold().split())


def script(text: str) -> str:
    letters = {unicodedata.name(c, "").split(" ")[0] for c in text if c.isalpha()}
    return " + ".join(sorted(letters)) or "no letters"


def method_summary(trials: tuple[Observation, ...]) -> str:
    if not trials:
        return "Awaiting human trials."
    delays = tuple(t.delay for t in trials if t.delay is not None)
    repeat_deletions = 0
    merged = 0
    exact = edits = reference_count = 0
    added: Counter[str] = Counter()
    punctuation: Counter[str] = Counter()
    for trial in trials:
        ref, raw = tokens(trial.reference), tokens(trial.raw)
        exact += ref == raw
        reference_count += len(ref)
        operations = Levenshtein.editops(ref, raw)
        edits += len(operations)
        punctuation.update(c for c in trial.raw if unicodedata.category(c).startswith("P"))
        for edit in operations:
            op, src, dest = edit.tag, edit.src_pos, edit.dest_pos
            if op == "insert":
                added[raw[dest]] += 1
            if op == "delete" and (ref[src] in ref[max(0, src-1):src] + ref[src+1:src+2]):
                repeat_deletions += 1
        pairs = {a + b for a, b in itertools.pairwise(ref) if a == b}
        merged += sum(word in pairs for word in raw)
    scripts = Counter(script(t.raw) for t in trials)
    latency = f"{median(delays):.2f} s" if delays else "unavailable"
    error_rate = f"{edits / reference_count:.1%}" if reference_count else "unavailable"
    lines = [
        (f"{len(trials)} trials. No insertion in {sum(not t.raw for t in trials)}. "
        f"Median insertion delay among results: {latency}."),
        f"Exact phrases: {exact}/{len(trials)}. Bol error rate: {error_rate}.",
        "Scripts by trial: " + ", ".join(f"{k} ({v})" for k, v in scripts.most_common()),
        (f"Deleted tokens in reference repeat runs: {repeat_deletions}. "
        f"Possible joined repeats (exact concatenations): {merged}."),
        "Punctuation: " + (", ".join(f"{k} ({v})" for k, v in punctuation.most_common()) or "none"),
        "Added words by token alignment: " + (", ".join(f"{k} ({v})" for k, v in added.most_common(10)) or "none"),
        "", "| Observed duration | Trials | Exact token matches | Median insertion delay |",
        "| --- | ---: | ---: | ---: |",
    ]
    for label, low, high in (("≤3 s", 0, 3), ("3–7 s", 3, 7), (">7 s", 7, float("inf"))):
        group = tuple(t for t in trials if low < t.duration <= high)
        times = tuple(t.delay for t in group if t.delay is not None)
        matches = sum(tokens(t.raw) == tokens(t.reference) for t in group)
        delay = f"{median(times):.2f} s" if times else "—"
        lines.append(f"| {label} | {len(group)} | {matches} | {delay} |")
    for tempo in ("slow", "medium", "fast"):
        group = tuple(t for t in trials if t.tempo == tempo)
        lines.append(f"\n{tempo.title()}: {len(group)} trials, "
                     f"{sum(tokens(t.raw) == tokens(t.reference) for t in group)} exact.")
    return "\n".join(lines)


def trial_conditions(trial: Observation) -> tuple[str, str, str, tuple[str, ...]]:
    return trial.tempo, trial.noise, trial.speaker, tokens(trial.reference)


def matched_tempos(
    trials: tuple[Observation, ...], wispr_conditions: set[tuple[str, str, str, tuple[str, ...]]],
) -> str:
    return ", ".join(sorted({t.tempo for t in trials if trial_conditions(t) in wispr_conditions})) or "none"


def report(trials: tuple[Observation, ...]) -> str:
    wispr = tuple(t for t in trials if t.method == "Wispr")
    whisper = tuple(t for t in trials if t.method == "Whisper")
    elevenlabs = tuple(t for t in trials if t.method == "ElevenLabs")
    wispr_conditions = {trial_conditions(t) for t in wispr}
    whisper_tempos = matched_tempos(whisper, wispr_conditions)
    elevenlabs_tempos = matched_tempos(elevenlabs, wispr_conditions)
    conditions = ", ".join(sorted({t.noise for t in wispr})) or "none"
    tempos = ", ".join(sorted({t.tempo for t in wispr})) or "none"
    return (
        "# Dictation behaviour\n\n"
        f"Wispr trials: {len(wispr)}/30. Speakers: {len({t.speaker for t in wispr})}/2. "
        f"Tempos: {tempos}. Settings: {conditions}. Matched Whisper tempos: {whisper_tempos}. "
        f"Matched ElevenLabs tempos: {elevenlabs_tempos}.\n\n"
        "## Wispr Flow\n\n" + method_summary(wispr) + "\n\n## Local Whisper\n\n" +
        method_summary(whisper) + "\n\n## ElevenLabs Scribe v3\n\n" +
        method_summary(elevenlabs) + "\n\n## Interpretation\n\n"
        "Bol error rate is total insertions, deletions and substitutions divided by reference bols. "
        "Counts use unedited insertions. Token comparisons ignore punctuation and case. "
        "Use the same script in the reference for meaningful token comparisons. "
        "Deletions and joins are alignment clues. Review raw trials before choosing repair rules.\n\n"
        "## Decisions for Anushka\n\nConfirm a phrase duration and the observed quirks to address in Phase 4 "
        "after reviewing the human trials.\n"
    )
