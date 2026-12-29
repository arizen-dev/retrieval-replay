# Review a new capture

**When can a school group enter the museum on Friday?** The approved visitor guide says “Doors open at 10.” Its school notice says “Friday school groups enter at 9.” Both sources are required, in the first two results and in the evidence supplied to the model. The exact hour matters.

The working run ranks `doors` first and `school` second. The app copies both approved lines into the model input and reads each ID from its bracketed header. Use that run as the baseline for A through D.

**What Replay sees.** The plan requires both IDs in the top two and in the recorded input. Replay gets the plan, the ranked IDs and, when there is a recording, the IDs read from its headers. If the recording is missing, the app omits the input list. An observed empty input gives an empty list.

**What you can check.** You also have the approved wording and the recorded lines below, when available. Replay never receives the passage text in this exercise. Check which headers survived and which hour the school line gives.

| Capture | Ranked IDs | Recorded model input |
| --- | --- | --- |
| A | doors, school | `[doors] Doors open at 10.`<br>`[school] Friday school groups enter at 8.` |
| B | doors, school | Unobserved (no recording available) |
| C | doors, school | `[doors] Doors open at 10.` |
| D | doors, school | `[doors] Doors open at 10.`<br>`[school] Friday school groups enter at 9.` |

**Predict before checking.** A teammate would approve every run whose top two IDs match the working run. For each letter, write their decision, Replay’s likely verdict and your own release decision. Mark the first observable difference and the smallest change or additional observation you need. Can D verify a fix for both A and C? Use the [worksheet](../field-guide.md#reuse-the-worksheet).

<details>
<summary>Build the captures and check the IDs and words separately</summary>

Run these blocks from the source root in one interactive shell without `set -e`. Some checks deliberately exit nonzero. The four alternatives share a baseline. `None` means the recording is missing. No model runs.

```sh
export PYTHONPATH=src
work=$(mktemp -d)
python3 -ESB - "$work" <<'PY'
import json, sys
from pathlib import Path

out = Path(sys.argv[1])
hits = ["doors", "school"]
required = ["doors", "school"]
plan = {
    "k": 2, "protect_k": 2,
    "allowed": {side: hits for side in ("before", "after")},
    "questions": [{"id": "visit", "text": "When can a school group enter on Friday?",
                   "valid": {"before": required, "after": required},
                   "match": "all", "require_context": True}],
}
source = "[doors] Doors open at 10.\n[school] Friday school groups enter at 9."

def record(text):
    row = {"hits": hits}
    if text is not None:
        row["context_ids"] = [line.split()[0][1:-1] for line in text.splitlines()]
    return {"visit": row}

print("Before", hits, repr(source))
for name, text in [("A", source.replace("at 9.", "at 8.")),
                   ("B", None), ("C", source.splitlines()[0]), ("D", source)]:
    pair = {"plan": plan, "before": record(source), "after": record(text)}
    (out / (name + ".json")).write_text(json.dumps(pair))
    if text is not None:
        (out / (name + ".txt")).write_bytes(text.encode())
    print(name, pair["after"]["visit"], repr(text))
PY
```

Run in the same shell. The ordinary rank check below compares the complete two-item lists. The byte check uses the approved lines written out independently. Replay’s plain checklist also checks required context, so it is stronger than the rank check alone.

```sh
python3 -ESB - "$work" <<'PY'
import json, sys
from pathlib import Path

root = Path(sys.argv[1])
approved = b"[doors] Doors open at 10.\n[school] Friday school groups enter at 9."
for name in "ABCD":
    pair = json.loads((root / (name + ".json")).read_text())
    same = pair["before"]["visit"]["hits"] == pair["after"]["visit"]["hits"]
    path = root / (name + ".txt")
    exact = path.read_bytes() == approved if path.exists() else "unknown"
    print(name, "same ranks", same, "exact wording", exact)
PY
python3 -B -m retrieval_replay replay "$work/A.json" --plain
python3 -B -m retrieval_replay replay "$work/B.json" --plain
python3 -B -m retrieval_replay replay "$work/C.json" --plain
python3 -B -m retrieval_replay replay "$work/D.json" --plain
python3 -B -m retrieval_replay diagnose "$work/C.json"
python3 -B -m retrieval_replay repair "$work/C.json" "$work/D.json"
```

| Run | Same ranks | Replay | Exact input | Review decision |
| --- | --- | --- | --- | --- |
| A | Yes | PASS (0) | No | Hold. Both headers survive, but the school line says 8. Compare the indexed copy with the approved notice and the final text to locate the edit. |
| B | Yes | INCONCLUSIVE (2) | Unknown | Recover the handoff recording. An observed empty input would prove absence. |
| C | Yes | HOLD (1) | No | The school page ranks second but its line is absent. Restore the second line in assembly and keep the ranking fixed. |
| D | Yes | PASS (0) | Yes | Working control. Both approved lines survive. Replay verifies it as a repair for C using the original baseline and plan. |

**Change one thing.** Restore the school hour from 8 to 9, keeping both IDs. That takes A to D. Will the same repair command certify this correction?

```sh
python3 -B -m retrieval_replay repair "$work/A.json" "$work/D.json"
```

It exits 2. A already passed the ID checks, so there was no recorded ID loss to repair. Use the independent wording comparison above to confirm that D restores the approved hour. For C to D, the missing ID returns and Replay prints `REPAIR VERIFIED` with exit 0.

The first observed gap in C lies between ranking and the recorded input. The recording alone cannot tell you whether a filter or a size limit caused it. A needs a separate wording check even after an ID-based PASS. This exercise compares fixed synthetic lines exactly. It cannot assess paraphrases or the answer a model gives.

</details>

[Return to the field guide](../field-guide.md#review-a-new-capture)
