# Compare hybrid retrieval with reranking

A required page can fall below the cutoff or stay near the top and miss the request. Which loss would restoring the original order fix? Run from the source archive with the CLI installed.

```bash
work=$(mktemp -d)
python3 -ESB examples/compare.py "$work/pairs"
retrieval-replay ablate "$work/pairs/changed.json" --format markdown
retrieval-replay ablate "$work/pairs/changed.json" --format json
retrieval-replay ablate "$work/pairs/repaired.json"
```

Both changed runs exit 1. In `rank`, reranking drops the permit below two. In `pack`, both ranked windows contain the fee, but the selected context loses it. The rollback exits 0. These are simulated orders with real fusion and packing. The command never reruns a model or estimates a causal effect.

Keep the judgments and both input rankings fixed. The two captures must agree on each input stage and the recorded fusion stage, including scores. Replay recomputes reciprocal rank fusion from one-based positions, breaking ties by ID. The recorded fusion can stop early, but every recorded ID must follow that order.

For example, two lists of ten can feed a reranker just the first five fused IDs. Record those five in baseline `hits`. The candidate must return exactly those IDs in its recorded rerank order. Replacing the fifth with the sixth makes the comparison unpaired, even if the first two stay correct. On rollback omit the rerank stage and keep the baseline order.

Replay recognizes `lexical dense rrf rerank` and the [guide search](LEARN.md#separate-retrieval-from-reranking) stages `bm25_rank trigrams rrf count`. For other names supply four distinct names in that order, for example `--stages words vec union cross`. Set `--rrf-constant N` to the producer’s offset (default 60). The check tests order. Different offsets can produce the same order. For typed garage evidence use `diff`.

Slices group questions requiring one match, multiple sources or refusal. To supply a fixed partition, pass `--slices FILE` with a JSON object such as `{"rank":"boat","pack":"bike","stable":"bike"}`. Cover every question exactly once. Each column counts complete protected windows among paired questions. Read lexical and dense as removing the other branch. Gains and losses compare hybrid to candidate. First-hit losses and missing individual required IDs can still block a change without altering these totals.

Findings group question IDs by observed failure and may overlap. A fusion miss or persistent miss alone is diagnostic. A protected regression, candidate context violation or scope breach yields HOLD (1), even alongside missing observations on other questions. Otherwise gaps yield INCONCLUSIVE (2) and no regression yields PASS (0). The JSON report includes the exit code. This separate command leaves `diff --format` available for input adapters.
