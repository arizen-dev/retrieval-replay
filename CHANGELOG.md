# Changes

## Unreleased · v0.6 candidate

Detailed comparisons now show retrieval signals for each question. Existing captures still work without new fields. The [two-turn replay](LEARN.md#annotated-trace-when-two-full-slots-disagree) shows how a conflicting fee can survive ranking and how to check approval before indexing. To verify an older report byte for byte, use its original release.

Read LlamaIndex retrieval end events and multi-span OTLP retrieval batches. Write a standalone offline HTML comparison directly from `diff`.

### Recheck an earlier typed report

Earlier builds could print **Typed evidence HOLD** and exit 0 when rank protection passed. A plan with `typed_evidence` now combines both checks, including in plain mode. A known conflict exits 1. Missing evidence without a violation exits 2. Plans without that field keep their original behavior.

Keep the old bundle and the build that produced it. To get the current decision, use the saved pair and a new directory.

```sh
retrieval-replay replay pair.json
retrieval-replay report pair.json rechecked
retrieval-replay verify pair.json rechecked
```

Run each line separately. For a conflict all three exit 1. `VERIFIED | HOLD` confirms the new files match the evidence and the change remains blocked. In the new typed JSON report, `verdict` is the combined decision and `rank_verdict` records rank and context protection. If you have only HTML, recover the original pair or regenerate it from the plan and captures.

### Migration from v0.5

Keep existing native, LangSmith, single-span OTLP and Responses commands. For LlamaIndex set `tags.question_id` before retrieval and preserve the returned node order. Filter OTLP batches to retrieval spans with one observation per plan question. Mixed batches and duplicate questions fail validation. See the [export contract](ARCHITECTURE.md#export-contract).

Use `--html NEW_FILE` for a readable comparison or `--export NEW_FILE` for machine replay. Keep the original plan and captures. The HTML alone cannot verify a repair.

## 0.1.0a9 · Developer preview

Compare two local JSONL captures with [diff](README.md#first-offline-run). It joins rows by question ID and uses the same checks, exports and repair workflow as saved JSON pairs.

## Source examples

[Run a local trial](docs/optimization.md#build-a-local-trial) with your own pages, aliases and search budget. The example writes a pair for the existing replay command.

## 0.1.0a8 · Developer preview

Compare a synthetic hybrid ranking with a reranked version under a fixed UTF-8 byte budget. The optional plan field `context_budget_bytes` prevents verifying a repair under a different declared budget. Existing plans still work. Keep the matching reader for archived reports. The [field guide](docs/field-guide.md) walks through the evidence and its limits.

## 0.1.0a7 · Developer preview

Compare saved rankings or local HTTP endpoints. Check the evidence in a ranked window and, when recorded, the final context. Export an offline report and check a repair against the same plan and baseline.

A partial capture could make a smaller denominator look like full coverage. Reports now show planned and observed counts when ranks are missing. The overall decision remains INCONCLUSIVE. First-hit coverage and complete evidence are separate measures.

Use this version for both report creation and verification. Retain the matching reader for older captures. The JSON report identifier `vela.report.v1` is retained for compatibility. The `planned` counts are additive. No stable Python API is promised.
