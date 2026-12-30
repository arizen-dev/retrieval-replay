# Retrieval Replay

[Check chunk integrity, position and citation drift in CI](GROUNDING.md).

[Follow a disputed fee through two turns and a corrected edition](TRACE.md).
[Compare hybrid and reranked results by slice in CI](ABLATION.md).

A practical guide to designing, evaluating and improving RAG systems.

[Start with a five-minute search on these files](LEARN.md). Follow the same result through trace exports, reranking, citation checks and a two-hop lookup.

Compare two local search runs question by question. From the source root in a Python 3.12 virtual environment, install the CLI and point it at your [sanitized local captures](SECURITY.md) and [plan](docs/usage.md#prepare-the-plan).

```sh
pip install -e .
retrieval-replay diff before.jsonl after.jsonl --plan plan.json
```

Already have sanitized retriever exports? Add `--format llamaindex`, `--format otlp`, `--format langsmith` or `--format openai` to the same command. Use `--html diff.html` for a standalone offline comparison in a new file. Both files need the same format and a stable question ID. [Check the accepted export fields](ARCHITECTURE.md#export-contract) before comparing. These adapters observe ranks only. See [when to use a different check and how to reproduce the 10,000-pair measurement](TRADEOFFS.md).

Each capture has one UTF-8 JSON object per question. Store source IDs in rank order in `hits`. If you record which sources made it into the final model request, put those IDs in `context_ids`. For a [local example](#first-offline-run), start in a fresh directory and save these three lines as `before.jsonl`.

```jsonl
{"id":"install","hits":["setup","requirements"],"context_ids":["setup","requirements"]}
{"id":"upgrade","hits":["migration"],"context_ids":["migration"]}
{"id":"remove","hits":["uninstall"],"context_ids":["uninstall"]}
```

## Five-minute review

- **Retrieval.** Did the search find every required source? If the requirements page never appeared, check indexing and access. If it slipped below the protected cutoff, inspect ranking.
- **Context.** If the page still ranks second but disappears from the request, inspect the template and space available for passages. Fetching more results may leave even less room.
- **Answer.** If the recorded IDs look right, compare the actual wording with the cited claim. Replay cannot tell whether the model saw the entire passage or answered faithfully.

## First offline run

A documentation team shortens the input for its package manual. The search results stay the same, but the installation prerequisites drop out of the request.

With the three lines above in `before.jsonl`, run this block on Linux to create the changed capture and plan. Use a fresh directory so the commands cannot overwrite your files. The IDs are illustrative. Keep your own captures and exports private.

```sh
sed 's/"context_ids":\["setup","requirements"\]/"context_ids":["setup"]/' before.jsonl > after.jsonl
cat > plan.json <<'JSON'
{
  "k": 2, "protect_k": 2,
  "allowed": {
    "before": ["setup","requirements","migration","uninstall"],
    "after": ["setup","requirements","migration","uninstall"]
  },
  "questions": [
    {"id":"install","text":"What do I need to install?","match":"all","require_context":true,
     "valid":{"before":["setup","requirements"],"after":["setup","requirements"]}},
    {"id":"upgrade","text":"How do I upgrade?","require_context":true,
     "valid":{"before":["migration"],"after":["migration"]}},
    {"id":"remove","text":"How do I remove it?","require_context":true,
     "valid":{"before":["uninstall"],"after":["uninstall"]}}
  ]
}
JSON
retrieval-replay diff before.jsonl after.jsonl --plan plan.json
```

Expect `HOLD` (exit 1) and `context missing: requirements`. All three questions still have their required sources in the first two hits. Only the installation request lost a source. The capture shows where the gap appears. Inspect the application to find its cause.

## Where the checks fit

Your application enforces access and records the results. Replay joins both captures by question ID in plan order. If you have ranks alone, omit `context_ids` and leave `require_context` out of the plan. An empty list records an observed empty input.

<img src="docs/figures/overview.png" width="382" alt="The app records ranked and selected source IDs before and after a change. Replay checks each question against the plan, then tests repairs against the same starting run.">

[Figure source (D2)](docs/figures/overview.d2) · [Open full size](docs/figures/overview.png)

HOLD means a protected result got worse or a required check failed. Missing required observations give INCONCLUSIVE unless another row exposes a source outside the allowed scope, which gives HOLD. A PASS can still leave an older miss unresolved. [Check the wording](docs/field-guide.md#check-the-actual-wording) and [verify the answer](docs/operations.md#verify-the-last-handoff) separately.

## Choose a route

- **Choosing between searches.** [Predict the decision at one result per query](TRADEOFFS.md#can-a-better-score-still-block-a-change), then run both searches on the local guides. [Check whether extra searches pay off](TRADEOFFS.md#should-a-partial-match-trigger-another-search) on a separate set of links.

- **Designing a retriever.** [Choose a baseline](docs/map.md#choose-a-baseline) and [decide when another stage is worth its cost](docs/map.md#when-to-add-another-stage).
- **Investigating a regression.** [Find the symptom](docs/map.md#diagnose-a-failure) and [compare individual questions](docs/field-guide.md#same-score-different-questions).
- **Testing your system.** Use [saved results](docs/usage.md#start-without-http) or [local endpoints](docs/usage.md#capture-and-review). [Calculate coverage](docs/field-guide.md#evaluate-a-release) and [record the release decision](docs/field-guide.md#reuse-the-worksheet).

## Topic index

| Field | Guides and exercises |
| --- | --- |
| Prepare | [Source versions and permissions](docs/map.md#prepare-the-corpus) · [Parsing, chunking and parent retrieval](docs/chunking.md) |
| Search | [Query planning and corrective retrieval](docs/query-planning.md) · [Sparse, dense and hybrid search](docs/search.md) · [Embedding and index migration](docs/search.md#migrate-embeddings-and-indexes) |
| Rank | [Reciprocal rank fusion](docs/search.md#recompute-a-fusion-decision) · [Cross-encoder reranking](docs/cross-encoders.md) |
| Connect evidence | [SQL, graph paths and entity identity](docs/paths.md) · [Multi-vector, multimodal and federated retrieval](docs/paths.md#if-one-lookup-cannot-finish-the-job) |
| Answer | [Context packing](docs/field-guide.md#inspect-the-packed-bytes) · [Generation, citation and abstention](docs/operations.md) |
| Operate | [Evaluation and splits](docs/operations.md#design-the-comparison) · [Monitoring, cost and rollback](docs/operations.md#run-and-recover) · [CLI and Haystack](docs/usage.md) |

## Run a change review

Use the files from the [offline run](#first-offline-run). Run each line separately. The first comparison and its replay deliberately exit 1. For a control, reuse the intact capture as the corrected output. In a real review, substitute a fresh capture from the repaired application.

```sh
retrieval-replay diff before.jsonl after.jsonl --plan plan.json --export broken.json
retrieval-replay replay broken.json --plain
retrieval-replay diff before.jsonl before.jsonl --plan plan.json --export fixed.json
retrieval-replay repair broken.json fixed.json
```

Look for `REPAIR VERIFIED` and exit 0. Keep the plan and baseline unchanged. Read the verdict alongside the exit code. Missing observations or invalid input can give INCONCLUSIVE (2). An import failure can also exit 1.

[Design and optimize a retrieval pipeline](docs/optimization.md) · [System map](docs/map.md) · [Build a local trial](docs/optimization.md#build-a-local-trial)

For practice, [compare two rankings](docs/exercises/first-run.md), [try a second search](docs/exercises/ferry.md) or [check the recorded wording](docs/exercises/museum.md).

[Install](docs/usage.md#install-from-source) · [HTML, JSON and CSV reports](docs/field-guide.md#find-the-missing-page) · [Contribute](CONTRIBUTING.md) · [Changes](CHANGELOG.md) · [Roadmap](ROADMAP.md)

## Project status

Developer preview 0.1.0a9 · [MIT license](LICENSE). Use synthetic inputs for service tests. Report a problem with a small invented example in [Issues](https://github.com/arizen-dev/retrieval-replay/issues). [Report security issues privately](SECURITY.md). Support is best effort.
