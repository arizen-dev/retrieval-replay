# Find the first place a source went missing

Use the Markdown files in this checkout as a search collection. You will make a release decision, read four kinds of trace, roll back a ranking change and check the words behind a citation. For a live project, start with the [input contract](ARCHITECTURE.md) and [limits](TRADEOFFS.md#when-not-to-use-this).

Start in the source root on Linux with Python 3.12 and SQLite FTS5. Keep one shell open. Run lines individually without `set -e`. Several checks deliberately return **1** (HOLD) or **2** (INCONCLUSIVE). **0** means the named check passed. The [local producer](benchmarks/learn.py) writes to a new directory. No installation, model or account is required.

## Level 1 Basic

**Five minutes.** The README link “System map” opens [map.md](docs/map.md). A search box should do the same. You can show three results but the reader opens the first. Predict whether matching the whole page instead of just headings will keep the right page first.

```sh
export PYTHONPATH=src
work=$(mktemp -d)
d="$work/guides"
python3 -B benchmarks/learn.py prepare "$d"
cat "$d/before.jsonl" "$d/after.jsonl"
python3 -B -m retrieval_replay diff "$d/before.jsonl" "$d/after.jsonl" --plan "$d/plan.json"
```

<details>
<summary>Read the decision</summary>

SQLite ranks `map` first using headings. Whole-page search returns `optimization` first and drops `map` from all three hits. Replay prints `HOLD map | map -> optimization | need map | rank 1 -> -`. The first `map` names the question. The next two IDs name the first results.

Open `plan.json`. The allowed guides stay fixed. The question requires `map`, and `protect_k=1` protects its first position. A direct first-hit assertion suffices for this one question. Keep the existing route until the change restores it. A passing comparison can still leave an older miss unresolved.

</details>

## Level 2 Intermediate

**Bring a trace.** The producer wrote the same measured ranks in four export layouts. It used local serializers, without calling a provider. Predict which facts you can still verify if the export lacks final context.

```text
OTLP span    LangSmith run    LlamaIndex event    Responses search
    |                |                 |                 |
    +----------------+-----------------+-----------------+
                     v
       question ID + ordered source IDs
                     |
plan --------------> diff ------> saved pair ------> replay
```

```sh
for fmt in otlp langsmith llamaindex openai; do
  python3 -B -m retrieval_replay diff "$d/before-$fmt.jsonl" "$d/after-$fmt.jsonl" --format "$fmt" --plan "$d/plan.json" --export "$d/$fmt.json"
done
python3 -B -m retrieval_replay inspect "$d/otlp.json"
python3 -B -m retrieval_replay diff "$d/before-llamaindex.jsonl" "$d/after-llamaindex.jsonl" --format llamaindex --plan "$d/plan.json" --html "$d/diff.html"
```

<details>
<summary>Check the projection before trusting it</summary>

Each comparison holds the same loss. Inspect should show `map, optimization, field-guide` before and `optimization, cross-encoders, operations` after. The trace and run IDs may differ. The stable question ID joins the rows.

| File | Source of rank order |
| --- | --- |
| OpenTelemetry OTLP JSON with OpenInference attributes | Numeric index in `retrieval.documents.N.document.id` |
| LlamaIndex RetrievalEndEvent | Array order of `nodes[].node.id_` |
| LangSmith retriever run | Array order of `outputs.documents[].id` |
| OpenAI Responses | Array order of one completed file search call’s `results[].file_id` |

For your own [sanitized files](SECURITY.md), check the [exact fields and limits](ARCHITECTURE.md#export-contract). Use a new export path. Match each projected ID to the original record before comparing. Empty results and absent ranks have different meanings. None of these adapters observes final context. Use a native capture with `context_ids` and `require_context` when you can observe the assembled request.

</details>

## Level 3 Advanced

### Separate retrieval from reranking

Find the guide linked as “Reciprocal rank fusion” in the README. Two searches contribute up to three candidates each. The baseline adds `1/(60 + rank)` per list. The candidate then sorts the same pool by raw query-term occurrences, preserving the fused order on ties. Predict what a long page that repeats the terms could displace.

```text
SQLite BM25 ---------+
                     +--> reciprocal rank fusion --> fixed pool
trigram cosine ------+                                  |
                                      +-----------------+--------------+
                                      v                                v
                                fused order                    frequency order
                                      |                                |
                                      +---------- protect #1 ----------+
```

The vector search counts overlapping three-character strings. This hybrid combines two lexical signals. It uses no learned embeddings or cross-encoder.

```sh
python3 -B -m retrieval_replay diff "$d/fused.jsonl" "$d/moved.jsonl" --plan "$d/fusion.json" --export "$d/broken.json"
python3 -B -m retrieval_replay diagnose "$d/broken.json"
python3 -B benchmarks/learn.py prepare "$work/rollback"
python3 -B -m retrieval_replay diff "$d/fused.jsonl" "$work/rollback/fused.jsonl" --plan "$d/fusion.json" --export "$d/fixed.json"
python3 -B -m retrieval_replay repair "$d/broken.json" "$d/fixed.json"
```

<details>
<summary>Locate the drift and defend the rollback</summary>

Both lists contain the four candidates in the fused pool. `search` is first after fusion and third after reranking. `field-guide` wins the occurrence count 57 to 21 over `search`. The required page was available before sorting. Increasing retrieval depth would leave the demonstrated ordering problem unresolved. Returning to fusion restores rank one. Expect `REPAIR VERIFIED` with the original baseline and plan. This proves recovery for one query.

</details>

### Verify the citation itself

The [fusion paragraph](docs/search.md#recompute-a-fusion-decision) says “A missing ID contributes zero.” The producer saves the paragraph and a copy cut just before “zero.” Both still contain text from the same guide. Predict whether the ID check will notice and which file supports the exact quotation.

```sh
python3 -B -m retrieval_replay diff "$d/whole.jsonl" "$d/clip.jsonl" --plan "$d/quote.json"
cat "$d/clip.txt"; echo
python3 -B benchmarks/learn.py cite "$d/clip.txt"
python3 -B benchmarks/learn.py cite "$d/absent.txt"
python3 -B benchmarks/learn.py cite "$d/whole.txt"
```

<details>
<summary>Resolve the apparent contradiction</summary>

Replay passes because both captures name `search` in the ranks and context. The separate quotation check holds the clipped text, leaves the missing file inconclusive and passes the intact passage. It checks literal inclusion in the local source and captured passage. A paraphrase needs a claim-level review. Neither check observes what a model believed or generated.

</details>

## Level 4 Frontier

### Attribute a multi-hop failure

Follow two actual links. Both faults below leave the destination unavailable. Predict how to tell them apart from the pages reached.

```text
README -- Reciprocal rank fusion --> search.md -- Reranking --> cross-encoders.md
```

```sh
python3 -B benchmarks/learn.py hops
python3 -B -m unittest discover -s tests -p test_learn.py -v
```

<details>
<summary>Turn the evidence into a regression test</summary>

The first and last runs reach both guides. With `search` excluded from the in-memory lookup, no page is reached and hop one fails. With `cross-encoders` excluded, the path reaches `search` and stops at hop two. Check the first missing edge before changing the ranker. After restoring `search`, rerun `hops` and check for `PASS` on the first `omit None` line because a missing first page can hide a missing `cross-encoders` page. These are local Markdown links. A direct link check suffices.

[The executable checks](tests/test_learn.py) compare projections to the original ranks, preserve pool membership, require a verified rollback, distinguish absent text from clipping and assert each failing hop. When adding a case, fix the required path and expected outcome before running it. Run the tests on the same source revision as the captures. The lab scripts print several observations per run. Use the test exit for automation.

</details>

### Decide what earns an extra search

Predict whether higher first-hit coverage can coexist with a protected loss. Then decide how many extra calls you would accept if two correct results move away.

```sh
python3 -B benchmarks/decision.py "$work/decision"
python3 -B benchmarks/expansion.py "$work/links"
python3 -B benchmarks/compare.py
```

<details>
<summary>Compare the plain control and the cost</summary>

The [20-query exercise](TRADEOFFS.md#can-a-better-score-still-block-a-change) reaches 18 correct first hits but loses one previously correct guide. Rolling back passes regression checks at 12/20, below the separate 16/20 floor. The [30-link split](TRADEOFFS.md#should-a-partial-match-trigger-another-search) spends 24 extra calls and displaces two correct guides. Keep the cheaper search under the stated rule.

The final command measures **10,000 paired comparisons** in 100 batches of 100. It performs 20,000 local searches, repeating 20 distinct queries 500 times. Compare `rows.plain` with `rows.replay`, then check discrepancies and unresolved rows. Both should report 1,000 holds. The script exits zero on agreement. Keep the plain control for this single-target rule. Use Replay for validated imports, diagnosis and repair. [Timing boundaries and limitations](TRADEOFFS.md#what-the-extra-check-costs) explain why this run cannot estimate live service capacity or user accuracy.

</details>

### Can the right ID carry the wrong evidence?

Two tenants use the same local guide IDs. Search uses headings, but the application delivers the guide body. Predict what a rank check will see after a body edit misses the index. Then predict the first failure if a cache keyed only by query serves the second tenant.

From the source root, run the [drift benchmark](benchmarks/drift.py).

```sh
PYTHONPATH=src python3 -B benchmarks/drift.py
```

<details>
<summary>Diagnose the first failing boundary</summary>

Each line compares 20 queries for each of two tenants. The two `rank_only` entries are actual Replay diffs against the original results, one per reader. Both pass throughout. The separate delivery check sees tenant identity and current bytes.

| Observation | First failure | What to check next |
| --- | --- | --- |
| Clean, rebuilt or partitioned | None among 36 hits. Four lookups return nothing. | Review coverage separately. |
| Missed update | One stale hit on `east/q16` | Compare the fusion paragraph to the source and rebuild East. |
| Shared cache | All 18 nonempty West results belong to East | Inspect the cache key. Partition by authorized scope and recheck on delivery. |
| Withdrawn | One indexed guide has left the allowed set | Suppress it immediately. Reindexing alone cannot authorize it. |
| Unavailable | 18 East hits lack current authority | Withhold them until the authoritative set is observable. |

An empty search is observed. An unavailable source of authority leaves delivery inconclusive. An already known tenant mismatch still blocks delivery. The script prints reader and question keys plus reasons, never rejected guide bodies. [Measurement limits](TRADEOFFS.md#when-the-index-lags) explain why a faster cache may fail.

</details>

### Annotated trace when two full slots disagree

A driver asks which garage handles the East permit, then asks “What is its fee?” Both garages are readable. The follow-up must retain East. **Predict before running.** If the first fee passage stays at rank one and both slots are full, can a second passage still change the decision?

From the source root, run these lines separately. The example uses fixed synthetic records. Each new directory contains a plan and two captures.

```sh
export PYTHONPATH=src
work=$(mktemp -d)
for case in clean drift missing conflict; do
  python3 -B examples/turns.py "$case" "$work/$case"
done
d="$work/conflict"
cat "$d/after.jsonl"
python3 -B -m retrieval_replay diff "$d/before.jsonl" "$d/after.jsonl" --plan "$d/plan.json" --html "$d/diff.html"
python3 -B examples/turns.py replay "$d"
```

| Observation | How to read it |
| --- | --- |
| Before indexing | As of 2026-06-01 the retired edition expires that day. Its body and the unapproved body stay unopened. |
| Turn 1 | The East permit selects one passage. One of two slots is enough. |
| Turn 2 in the HTML | Both sides put `fee` first. The second ID changes from `notice` to `notice-v2`. Two topic matches give `top_score=1`, `mean_top3=1`, `slot_utilization=2/2` and `fallback_penalty=0` on both sides. |
| Turn 2 in the separate gate | The [edition table](src/retrieval_replay/garage.py) gives 17 for the primary fee and 26 for the replacement notice. Both detailed diff and HTML show **Rank protection PASS** and **Typed evidence HOLD**. The second turn records `conflicting_passages=true`. The diff exits 0 for rank protection. The independent replay exits 1. Reconcile the editions before answering. |

The clean control passes both checks. Drift switches the follow-up to West and both checks hold. Missing context gives exit 2. Run `replay` on the saved directory to inspect the recorded selections without repeating retrieval. This exercise compares one structured fee per edition. It cannot infer contradictions in free text or establish a real policy’s legal validity. [Read the signal contract](ARCHITECTURE.md#retrieval-signals).
