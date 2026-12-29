# Retrieval Replay

A practical guide to designing, evaluating and improving RAG systems.

Use the Python tool to find missing evidence and verify a repair against the original run. It compares rankings for the same questions and, when available, the source IDs recorded in the model input.

[Design and optimize a retrieval pipeline](docs/optimization.md) if you are starting from a question and a set of sources. The [system map](docs/map.md) covers retrieval-augmented generation (RAG) from source preparation to answer evaluation. A matching ID can hide an edited passage. Check the wording and the answer separately.

[Build a local trial](docs/optimization.md#build-a-local-trial) with your own pages and questions. Check whether an extra search recovers enough evidence to justify its cost.

The field guide shows [how rankings change after a repair](docs/field-guide.md#inspect-and-replay) and [where a source can disappear on its way to the model](docs/field-guide.md#two-ways-to-lose-evidence). Start with the [first offline run](#first-offline-run) to try the review before seeing the results.

## First offline run

A search change moves the locker deposit to first place but drops the current badge replacement guide to second. The number of correct first results stays the same. The release rule protects each previously correct first result. Would you keep the change?

Run the **repair** first, then remove `repaired` to test the original change. Use CPython 3.12 from the source root on Linux. The example uses synthetic data and needs no installation, account, model or network.

```sh
PYTHONPATH=src python3 -B -m retrieval_replay demo repaired
```

<details>
<summary>Check the repair and the original change</summary>

Look for `Questions with a valid first hit | 1/2 -> 2/2` and `PASS | no new loss on these checks` (exit 0). Without `repaired`, the total stays at 1/2, but the badge question now fails. Replay returns HOLD (exit 1). [Inspect both runs and verify the repair](docs/field-guide.md#inspect-and-replay).

Neither run checks the model input. [Try a new capture](docs/field-guide.md#review-a-new-capture) where both sources rank well.

</details>

## Where the checks fit

A search result can rank well and still be left out of the request. For example, a long notice about opening hours can use up the space needed for a fee schedule. To check for this loss, record the source IDs again after the application has selected the passages that fit.

Your application must enforce access permissions. Replay can read two saved runs or collect them from two local endpoints. The first demo checks ranks alone. The [change review](#run-a-change-review) checks both the ranking and the recorded input.

<img src="docs/figures/overview.png" width="382" alt="The app records ranked and selected source IDs before and after a change. Replay checks each question against the plan, then tests repairs against the same starting run.">

[Figure source (D2)](docs/figures/overview.d2) · [Open full size](docs/figures/overview.png)

HOLD means a protected result got worse or a required check failed. If the required recording is missing, the result is INCONCLUSIVE. A PASS can still leave an older miss unresolved. [Check the wording](docs/field-guide.md#check-the-actual-wording) and [verify the answer](docs/operations.md#verify-the-last-handoff) separately.

## Choose a route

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

Read the [rank and packing diagram](docs/field-guide.md#two-ways-to-lose-evidence), then [test 114 and 115 bytes](docs/field-guide.md#try-the-case). Reverting the simulated reranker under the original limit gives `REPAIR VERIFIED` and exit 0. The [separate packing exercise](docs/field-guide.md#inspect-the-packed-bytes) changes how passages are selected and counts ID labels in its budget.

Read the verdict and exit together. Missing observations or invalid inputs can return INCONCLUSIVE (2). An import failure can also exit 1.

[Install](docs/usage.md#install-from-source) · [HTML, JSON and CSV reports](docs/field-guide.md#find-the-missing-page) · [Contribute](CONTRIBUTING.md) · [Changes](CHANGELOG.md) · [Roadmap](ROADMAP.md)

## Project status

Developer preview 0.1.0a8 · [MIT license](LICENSE). Use the CLI with trusted synthetic data. Report a problem with a small invented example in [Issues](https://github.com/arizen-dev/retrieval-replay/issues). [Report security issues privately](SECURITY.md). Support is best effort.
