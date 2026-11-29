# Digitising a Kathak piece

Start with [the worked example](../data/ground_truth/EXAMPLE.json), one avartan of the Teentaal theka from the build plan. Save each actual piece in its own JSON file in `data/ground_truth/`. The example is validated and excluded from evaluation.

| Field | What to enter |
| --- | --- |
| `id` | A unique, permanent piece identifier. The split follows this identifier even if you rename the file. |
| `tal_id` | `teentaal` |
| `tempo_mpm` | The positive tempo in matras per minute |
| `start_matra` | The matra of the first written cell, from 1 to 16 |
| `speaker` | The speaker’s identifier |
| `cells` | Cells in performance order. Each has a one-based avartan and matra, and an ordered array of canonical Roman bol names from the lexicon. |

Group bols on the same matra in one cell. Keep every repetition. For example, if two Dhin bols fall on the same matra, write `"bols": ["Dhin", "Dhin"]`. Use separate cells if they fall on different matras. Only enter placements you know. An omitted position carries no timing or hold/rest inference.

Review the [seed lexicon](../data/lexicon.json) before entering pieces. Use `variants` for confirmed spoken forms. The `aksharas` field records the bol’s syllable count.

From the repository root, run:

```sh
uv run python scripts/validate_ground_truth.py
uv run python scripts/split_ground_truth.py
```

The validator checks the tal, lexicon and piece files, including cell order, matra bounds, duplicate IDs and unknown bols. Fix reported errors before generating the split. The split uses SHA-256 of each UTF-8 piece ID modulo 100, assigning buckets 0–79 to dev and 80–99 to test. The proportion is approximate for a finite collection. Adding another piece preserves existing memberships. Keep test pieces for final evaluation.
