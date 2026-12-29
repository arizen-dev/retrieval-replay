# Follow one disputed parking fee to recovery

The permit desk answers a driver's first question about East Garage. The next question is “What is its fee?” Two notices reach the reader. **Predict which check catches a bad second price when the right fee remains first.**

Use Python 3.12 with the package installed and run from an extracted source archive. The commands below deliberately produce exits 1 and 2. Run them in Bash without automatic exit on error.

```bash
work=$(mktemp -d)
for case in conflict missing recovered; do
  d="$work/$case"
  python -IB examples/turns.py "$case" "$d"
  retrieval-replay diff "$d/before.jsonl" "$d/after.jsonl" \
    --plan "$d/plan.json" --html "$d/diff.html"
done
python -IB examples/turns.py replay "$work/conflict"
```

| Trace | Evidence and decision |
| --- | --- |
| 01 · Admission | The [producer](examples/turns.py) skips a denied body and a notice expiring on the cutoff day. Both garages are readable. |
| 02 · Resolve “its” | Turn one selects East. On turn two the primary passage says 17. Open the conflict report and check the second ID, `notice-v2`. |
| 03 · Compare | `Rank protection PASS \| Typed evidence HOLD` means diff exits 0 while the turn check exits 1. Both slots match the topic. The second fee is 26. Pause the answer. |
| 04 · Remove the observation | `missing` withholds the final selection. Both checks exit 2. No one has established which passages were sent. |
| 05 · Correct the notice | `recovered` replaces the disputed edition with `notice-v3` at 17. The baseline, first turn, required fee and cutoff stay fixed. Both checks now pass. Replay of the original conflict still holds. |

This is a new approved edition, so the candidate allowlist changes. Keep both plans. The same-plan `repair` command cannot certify this migration. The [typed check](src/retrieval_replay/garage.py) knows only this fixture’s editions and scalar claims. It cannot judge prose or prove a generated answer correct.
