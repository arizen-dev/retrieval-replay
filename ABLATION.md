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

Use a validated pair with identical judgments, matching lexical and dense stages, and the same full candidate pool. The baseline must follow reciprocal rank fusion (constant 60, ties by ID). The candidate follows its recorded rerank stage or the original fusion on rollback. No backfill. Missing or inconsistent comparisons are unpaired. For typed garage evidence use `diff`.

Slices group questions requiring one match, multiple sources or refusal. To supply a fixed partition, pass `--slices FILE` with a JSON object such as `{"rank":"boat","pack":"bike","stable":"bike"}`. Cover every question exactly once. Each column counts complete protected windows among paired questions. Read lexical and dense as removing the other branch. Gains and losses compare hybrid to candidate. First-hit losses and missing individual required IDs can still block a change without altering these totals.

Findings group question IDs by observed failure and may overlap. A fusion miss or persistent miss alone is diagnostic. A protected regression, candidate context violation or scope breach yields HOLD (1), even alongside missing observations on other questions. Otherwise gaps yield INCONCLUSIVE (2) and no regression yields PASS (0). The JSON report includes the exit code. This separate command leaves `diff --format` available for input adapters.
