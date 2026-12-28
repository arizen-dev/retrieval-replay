# Retrieval Replay

A search change puts the locker deposit first but moves the badge replacement guide down a place. The number of correct first results stays the same. **Would you ship the change?**

**Review the evidence** · [Compare ranks before the change, after it and after repair](docs/field-guide.md#inspect-and-replay). If the right page ranks well but the answer is incomplete, [compare ranked and packed source IDs](docs/field-guide.md#two-ways-to-lose-evidence).

**Try it yourself** · Leave those tables closed until you’ve made your call.

## First offline run

The first command tests the **repair**. The rule protects every correct first result. Predict which question will fail when you remove `repaired`.

Run from a source copy on Linux with CPython 3.12. This synthetic check needs no install, account, model or network.

```sh
PYTHONPATH=src python3 -B -m retrieval_replay demo repaired
```

<details>
<summary>Check the repair and the original change</summary>

Look for `Questions with a valid first hit | 1/2 -> 2/2` and `PASS | no new loss on these checks` (exit 0). Now remove `repaired` and run again. The deposit rises to first. The current badge guide slips to second. A different question fails, still 1/2. Replay returns HOLD (exit 1). [Inspect both runs and verify the repair](docs/field-guide.md#inspect-and-replay).

Neither run checks the model input. [Try a new capture](docs/field-guide.md#review-a-new-capture) where both sources rank well.

</details>

## Where the checks fit

In retrieval-augmented generation (RAG), an app looks up sources and fits selected passages into a request before a model writes an answer. A fee can rank second but get squeezed out by a long notice about opening hours. [Try the three questions](#run-a-change-review) or [trace the two failures](docs/field-guide.md#two-ways-to-lose-evidence).

Your app enforces permissions. Give Replay two saved runs or connect two local endpoints. Each source has an identifier (ID). The first demo checks ranks alone. The example below also checks which IDs the app recorded after fitting passages into the request.

<img src="docs/figures/overview.png" width="382" alt="The app records ranked and selected source IDs before and after a change. Replay checks each question against the plan, then tests repairs against the same starting run.">

[Figure source (D2)](docs/figures/overview.d2) · [Open full size](docs/figures/overview.png)

A new ranking loss or a failed input requirement means HOLD. A missing required recording means INCONCLUSIVE. After a fix, repeat the same checks against the original run. PASS can leave an old ranking miss in place. Even a matching ID can hide an edited rule. [Check the wording](docs/field-guide.md#check-the-actual-wording) and [verify the answer](docs/operations.md#verify-the-last-handoff) separately.

## Choose a route

| Goal | Start here | What you will decide |
| --- | --- | --- |
| Learn the field | [RAG system map](docs/map.md) → [offline exercises](docs/map.md#learn-by-running) | Where retrieval ends, what the model receives and what needs independent checking |
| Design a system | [Compare baselines](docs/map.md#choose-a-baseline) → [advanced options](docs/map.md#when-to-add-another-stage) | Whether a lookup, a search index or a more complex route earns its cost |
| Debug a regression | [Find your symptom](docs/map.md#diagnose-a-failure) → [inspect a capture](docs/field-guide.md#same-score-different-questions) | Which question changed and which observation to collect next |
| Test your retriever | [Connect saved results](docs/usage.md#start-without-http) or [local endpoints](docs/usage.md#capture-and-review) | What to record and how to protect evidence |
| Review a release | [Calculate coverage](docs/field-guide.md#evaluate-a-release) → [fill in the worksheet](docs/field-guide.md#reuse-the-worksheet) | What to hold, what remains unknown and when to roll back |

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

Use a fresh shell in the source root. Run the lines separately, since both comparisons deliberately return HOLD (1).

```sh
export PYTHONPATH=src
work=$(mktemp -d)
python3 -ESB examples/compare.py "$work/test"
python3 -B -m retrieval_replay replay "$work/test/changed.json" --plain
python3 -B -m retrieval_replay diagnose "$work/test/changed.json"
python3 -B -m retrieval_replay repair "$work/test/changed.json" "$work/test/repaired.json"
```

**After reranking, only one of three questions passes both checks.** The top two still cover two questions. The 112-byte input also covers two. They are different pairs.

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
