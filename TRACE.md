# Follow one disputed parking fee to recovery

A driver asks about East Garage, then asks “What is its fee?” Two notices reach the reader. **If the right fee still ranks first, which check catches the conflicting price?**

Use Python 3.12 with the package installed and run from an extracted source archive. The commands below deliberately produce exits 1 and 2. Run them in Bash without automatic exit on error.

```bash
work=$(mktemp -d)
for case in clean drift conflict missing recovered; do
  d="$work/$case"
  python -IB examples/turns.py "$case" "$d"
  echo "Turn check exited $?"
  retrieval-replay diff "$d/before.jsonl" "$d/after.jsonl" \
    --plan "$d/plan.json" --html "$d/diff.html"
  echo "Combined diff exited $?"
done
python -IB examples/turns.py replay "$work/conflict"
```

| Trace | Evidence and decision |
| --- | --- |
| 01 · Admission | The [producer](examples/turns.py) prints `opened 4/6 bodies` on June 1. Both the denied and expiry-day read counts must be zero. |
| 02 · Resolve “its” | In `clean`, both East notices say 17. In `drift`, the follow-up switches to West. Both checks exit 1 despite a readable source. |
| 03 · Compare | `Rank protection PASS \| Typed evidence HOLD` means the right fee stayed first, but the selected notices disagree. Both `diff` and the turn check exit 1. Open `conflict/diff.html` and choose **Inspect t2**. The first fee stays 17 but `notice-v2` says 26. Pause the answer. |
| 04 · Remove the observation | `missing` withholds the final selection. Both checks exit 2. No one has established which passages were sent. |
| 05 · Correct the notice | `recovered` replaces the disputed edition with `notice-v3` at 17. The baseline, first turn, required fee and cutoff stay fixed. Both checks now pass. Replay of the original conflict still holds. |

This is a new approved edition, so the candidate allowlist changes. Keep both plans. The same-plan `repair` command cannot certify this migration. The [typed check](src/retrieval_replay/garage.py) knows only this fixture’s editions and scalar claims. It cannot judge prose or prove a generated answer correct.
