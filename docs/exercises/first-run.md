# Practice with saved search results

## First offline run

The locker deposit moves up to first place. The current badge replacement guide slips to second. The count of correct first hits stays flat. Would you ship if every previously correct first result had to stay first?

Run the repair first. Remove `repaired` to see the original change. These fictional records run offline from the project root on Linux with CPython 3.12. No installation is needed.

```sh
PYTHONPATH=src python3 -B -m retrieval_replay demo repaired
```

<details>
<summary>Check the repair and the original change</summary>

Look for `Questions with a valid first hit | 1/2 -> 2/2` and `PASS | no new loss on these checks` (exit 0). Without `repaired`, the total stays at 1/2, but the badge question now fails. Replay returns HOLD (exit 1). [Inspect both runs and verify the repair](../field-guide.md#inspect-and-replay).

Neither run checks the model input. [Try a new capture](museum.md) where both sources rank well.

</details>

## Run a change review

This example compares a hybrid search with a simulated reranker. The first two results must contain the required sources, and the same sources must fit in the recorded input. Run the lines separately in a fresh shell from the source root. Both comparisons deliberately return HOLD (1).

```sh
export PYTHONPATH=src
work=$(mktemp -d)
python3 -ESB examples/compare.py "$work/test"
python3 -B -m retrieval_replay replay "$work/test/changed.json" --plain
python3 -B -m retrieval_replay diagnose "$work/test/changed.json"
python3 -B -m retrieval_replay repair "$work/test/changed.json" "$work/test/repaired.json"
```

Only the key return question passes both checks. The permit falls to third but still fits in the 112-byte input. The locker fee stays second but the café hours leave too little room for it. Each check passes two of three questions, with a different failure.

| Question | All required IDs in top two? | All in packed input? |
| --- | --- | --- |
| Boat hire | No, permit third | Yes |
| Locker fee | Yes, fee second | No, only café hours fit |
| Key return | Yes | Yes |

Read the [rank and packing diagram](../field-guide.md#two-ways-to-lose-evidence), then [test 114 and 115 bytes](../field-guide.md#try-the-case). Reverting the simulated reranker under the original limit gives `REPAIR VERIFIED` and exit 0. The [separate packing exercise](../field-guide.md#inspect-the-packed-bytes) changes how passages are selected and counts ID labels in its budget.

Read the verdict and exit together. Missing observations or invalid inputs can return INCONCLUSIVE (2). An import failure can also exit 1.

[Return to the quickstart](../../README.md#first-offline-run)
