# Compare two searches under a call limit

A ferry passenger asks for a **cycle ticket**. They need the price and the booking rule for a bicycle. A second passenger needs the gate closing time. The [three short pages](../../examples/ferry.json) are the whole collection for this exercise.

Read the pages first. Which ones would a literal word search find? Compare it with a search that also looks up *bicycle* for *cycle*. Keep the first two hits. Require complete evidence on both questions and allow three searches per route across the batch. **Would you spend the third search?** Predict what happens at a limit of two.

From a clean source checkout on Linux with Python 3.12, run the [trial](../../examples/trial.py) offline. Use a fresh output name each time. If the trial fails, stop before replaying a file.

```sh
work=$(mktemp -d)
export PYTHONPATH=src
python3 -B examples/trial.py examples/ferry.json "$work/pair.json" --max-calls 3 --min-complete 2
python3 -B -m retrieval_replay replay "$work/pair.json" --plain
python3 -B examples/trial.py examples/ferry.json "$work/tight.json" --max-calls 2 --min-complete 2
python3 -B examples/trial.py examples/ferry.json "$work/relaxed.json" --max-calls 2 --min-complete 1
```

<details>
<summary>Check the page IDs, then apply the two limits</summary>

The baseline finds `fare` for *ticket*. Expansion adds `bike` for *bicycle*. Both routes find `gate` in one search. The baseline uses two calls and completes one question. Expansion uses three calls and completes both.

| Call limit per route | Minimum complete | Decision | Reason |
|---:|---:|---|---|
| 3 | 2 | TRIAL expanded | The extra call recovers the booking rule. |
| 2 | 2 | HOLD | One route misses the rule. The other costs an extra call. |
| 2 | 1 | KEEP baseline | Only the baseline meets both limits. |

All three pairs have the same rankings. Replay returns `PASS` each time because the change preserves the protected ranking evidence. The trial applies the limits separately. Keep the case, limits and trial output alongside the pair.

</details>

As a check, add `"gate": "ticket"` to the alias map and allow four calls. The new tie puts `fare` ahead of `gate`. Both required sets still fit, but the second passenger loses a correct first hit. Replay holds the change. Remove that alias and try again with a fresh file.

[Try your own questions](../optimization.md#try-your-own-questions)
