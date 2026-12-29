# When to use Replay

Use Replay when a specific change might displace a required source. A held question gives you an ID to investigate even if another question improved. A PASS can include an unchanged miss. Set an absolute coverage target separately if the baseline is weak.

## When NOT to use this

| Decision | Better evidence |
| --- | --- |
| Can this reader access a source now? | Enforce authorization in the application and recheck at delivery. An allowlist examines recorded IDs after the fact. |
| Did the final request include the exception verbatim? | Compare the actual delivered bytes to trusted text. Stable IDs can hide truncation or changed content. |
| Did the model answer correctly? | Check individual claims against the source edition and assess refusals separately. |
| Which tool call supplied a result? | Inspect the ordered trace. Multiple calls or mixed retrievers need explicit attribution before comparison. |
| Will the service meet a latency target? | Measure the running service with representative traffic, payloads and concurrency. |

For a single invariant, a direct assertion against the captured list may suffice. Use native JSONL when you have stages or packed IDs. Provider projections discard those details. For larger studies, keep each question pair together, freeze the same policy across batches and account for every batch, including incomplete ones.

## Can a better score still block a change?

A search box opens one guide directly. Should it match only headings? Use **one search and one hit** per question on both sides. The [20 navigation queries and targets](benchmarks/compare.py) are fixed before ranking. Each target names the guide that should open. The ten source files are the same on both sides. Here each query counts once.

**Predict before running.** The full guide mentions `vehicle bulletin` in the body of the paths guide. The headings omit those words. What happens if a change gets more questions right but loses this one? Would returning to the old search be enough? What if a different question has no record?

Apply two rules independently. At least **16 of 20** questions must open the assigned guide. Protect each previously correct first result and each previously nonempty response. A known violation blocks the change. An unresolved comparison needs evidence before approval. The floor is a local exercise requirement, not a recommended service target.

<details>
<summary>Run the comparison and check your prediction</summary>

From the source root with Python 3.12 and SQLite FTS5, use a new directory. The [producer](benchmarks/decision.py) runs four fresh searches per question across the original, changed and two repeat captures. It writes the plan, native JSONL and each diff transcript. Its exit status checks the experiment. Read each JSON line’s `decision` for the release call.

```sh
export PYTHONPATH=src
work=$(mktemp -d)
python3 -B benchmarks/decision.py "$work/search"
cat "$work/search/changed.txt"
```

| Comparison | Correct out of 20 | Floor | Replay diff | Decision |
| --- | ---: | --- | --- | --- |
| Full → headings | 18 | PASS | HOLD | HOLD |
| Full → restored full | 12 | HOLD | PASS | HOLD |
| Headings → repeated headings | 18 | PASS | PASS | PASS |
| Headings → repeat missing q0 | 17–18 | PASS | INCONCLUSIVE | UNKNOWN |
| Full → headings missing q0 | 17–18 | PASS | INCONCLUSIVE | HOLD |

Seven questions gained their target (`q3 q4 q5 q7 q8 q9 q16`). Eleven kept it. Only `q12` lost a correct first hit. Both `q12` and `q17` now return nothing. For `q17` (`embedding migration`), the full search opened the wrong guide. Count that as a persistent miss and a new empty response, never a second lost first hit.

The repeat checks stability against a different baseline. Its PASS cannot clear the original loss. Restoring full search removes the regression but leaves eight misses. Keep the existing route while investigating. Reconsider the change when a fresh comparison against the original full search preserves its correct and nonempty results, reaches 16 and accounts for every question.

The direct check reads the same files by ID. With complete records it agrees with Replay on protection. Keep that simple check for this fixed rule. Replay explains individual rank changes but does not enforce the absolute floor. Removing the first line from a fresh capture leaves `q0` unknown. Replay rejects the incomplete file. The direct check still sees the known loss on `q12` in the last comparison. Recover the missing observation and address the loss separately.

For your own files, freeze the same plan and one allowed target per question before collecting ranks. Save both [native captures](README.md) at `k=1`. Join the two lists by question ID and count exact first hits over **all** planned questions. Add missing observations to the observed count for the best possible coverage. If even that misses the floor, hold. Otherwise leave a floor that depends on missing results unresolved. Check individual losses separately with `retrieval-replay diff before.jsonl after.jsonl --plan plan.json`. These ranks say nothing about final input or answer quality.

</details>

## Reproduce the local comparison

On Linux with Python 3.12 and SQLite FTS5, run from the source root. Add `--save NEW_DIR` to retain the 100 plans and 200 JSONL files. Otherwise the files are temporary.

```sh
PYTHONPATH=src python3 -B benchmarks/compare.py
```

[The benchmark](benchmarks/compare.py) indexes ten Markdown guides from this checkout. It runs each query against the whole guide and then restricts matching to lines starting with `#` in the same index. Both searches use OR across terms, FTS5 BM25 order, a source name tie-break and at most three hits. Each search writes its actual ranked IDs in a LangSmith retriever run shape. No SDK or service is required.

**Twenty queries, each reused 500 times.** Each query has one preselected navigation target shared across both searches. The 10,000 pairs exercise file processing and comparison in 100 batches of 100. There are only 20 distinct relevance judgments. Neither the short queries nor their labels constitute a sample of user traffic.

| Target position | Whole guide | Headings only |
| --- | ---: | ---: |
| First | 6,000 | 9,000 |
| Within three | 9,000 | 9,000 |

The same overall top-three count hides two losses. For `vehicle bulletin`, the paths guide fell from first to absent. For `embedding migration`, the search guide fell from third to absent. Both candidate lists were empty. These two unresolved retrieval failures account for all 1,000 held pairs. The 500 first-hit losses are included in those 1,000. No target was absent on both sides.

## What the extra check costs

The plain control independently reads the saved runs and plans with the standard library. It checks first place, membership in the three hits and a newly empty list. Replay uses `diff --format langsmith` on those same files. The script compares both ranks and the decision per question plus each batch exit. A discrepancy or unaccounted question fails the benchmark.

One local run with Python 3.12.13 and SQLite 3.50.4 measured the following wall times.

| Work | Seconds |
| --- | ---: |
| Index, run 20,000 searches and write plans and captures | 1.2181 |
| Plain control | 0.1879 |
| Replay CLI in the same process | 0.9675 |

Both checks reported 5,500 OK, 3,500 GAIN and 1,000 HOLD. All 100 batches held. There were zero row or batch discrepancies and zero unresolved comparisons. Peak RSS for the whole process was 22,688 KiB. Check order alternates by batch. Replay time includes argument parsing, scope validation, console formatting and reading the output back. Timings exclude interpreter startup and cleanup. File caching, host load, SQLite version and guide edits can change the results.

Keep the plain check for this fixed single-target rule if you control the inputs. Replay adds validation, scope checks and a reusable comparison format. This run measures no advantage in detecting these losses. It does not evaluate answer quality, production latency or live provider behavior.

## Should a partial match trigger another search?

Try a different query set on the same ten guides. Each query is the visible text of a README link. The target is its linked guide, ignoring the section. The search box opens one result. A wrong destination costs the reader a detour.

**Predict first.** A headings-only search for “System map” opens the right guide, but its headings lack one of the terms. Should the application replace that result with a full-text match? Would filling every empty result justify the extra calls?

The [experiment](benchmarks/expansion.py) uses a fixed rule. First search headings. If there is no hit or the winning guide’s combined headings lack any query term, search the whole guide index once. Use that result when present. Both searches use FTS5 with OR across terms, BM25 ranking and a stable source tie-break. Compare this with a third policy that retries only empty results. Keep nonempty hits if a retry returns nothing. Exclude routes that lose a correct destination, then minimize declared cost. On ties prefer headings, then empty-only.

From the source root with Python 3.12 and SQLite FTS5, use a fresh directory. The script prints the measured decision and saves the direct observations. The independent checklist command exits 1 on a protected loss.

```sh
export PYTHONPATH=src
work=$(mktemp -d)
python3 -B benchmarks/expansion.py "$work/links" --costs 20 10 1
python3 -B -m retrieval_replay diff "$work/links/before.jsonl" "$work/links/after.jsonl" --plan "$work/links/plan.json" --plain
```

<details>
<summary>Compare the calls and the displaced results</summary>

| Route | Search calls | Correct first result | Empty | Wrong nonempty |
| --- | ---: | ---: | ---: | ---: |
| Headings | 30 | 10 | 7 | 13 |
| Selective expansion | 54 | 14 | 0 | 16 |

**Keep headings for this comparison.** The 24 extra calls gained six destinations and lost two. Ten nonempty first results changed. Four changes corrected a wrong match, four exchanged one wrong guide for another, and two displaced the target. Of seven empty results filled, only two were correct.

Open `diff.txt` alongside `plan.json`. On `q19` (“Multi-vector, multimodal and federated retrieval”), expansion replaced `paths` with `map`. On `q26` (“System map”), it replaced `map` with `optimization`. The direct comparison and Replay both hold the change. The simple check suffices for this rule. Reconsider only if another frozen comparison improves coverage without those protected regressions.

**Set prices before running.** The three nonnegative integers price a wrong destination, a blank and each lookup, including the first. Correct destinations have no penalty. Before opening the index the producer saves the prices, policies and split digest in `costs.json`. These default units illustrate a preference, not observed customer costs. A retry already run for selective expansion also supplies the empty-only route. Each route pays only for the lookups it would dispatch.

| Route | Wrong | Blank | Calls | Total at 20, 10, 1 | Wrong cost at break-even against headings |
| --- | ---: | ---: | ---: | ---: | ---: |
| Headings | 13 | 7 | 30 | 360 | — |
| Empty-only | 18 | 0 | 37 | 397 | 63/5 |
| Selective | 16 | 0 | 54 | 374 | 46/3 |

Empty-only gains two correct destinations. Its saving is seven blank penalties minus five extra wrong penalties and seven extra lookup costs. With a free lookup, equality occurs at **1.4 times the blank penalty**. At the example lookup price, a wrong result below 12.6 units favors empty-only. Selective loses two protected targets even when cheaper. The `diff` field still compares selective against headings. The `choice` field considers all eligible policies.

The matrix reports exact fractions in the same units as the inputs. A null threshold means equal wrong counts. Compare savings directly in that case. These 30 destinations were already known when empty-only was proposed. Recording costs before lookup makes the replay reproducible. It cannot turn these questions into fresh validation. Freeze the policy and prices independently before drawing new questions.

In `calls.jsonl`, `retry: null` means no second search and `[]` means an observed empty list. Both routes reuse the first search. The 54 calls include the 30 initial searches. Index construction and loading heading terms are separate setup work. These are local search counts, with no measured latency or service price.

</details>

**Split limits.** Before ranking, the script verifies a pinned digest of 30 ordered label and destination pairs. It keeps the first occurrence of each normalized README link label pointing to a top-level guide and excludes the 20 prior normalized queries. Normalization lowercases ASCII alphanumeric tokens and drops the fixed words in `STOP`. The ranker receives query terms and indexed text. Destination labels are used for scoring. The guides share vocabulary and links with the README. An editorial destination is one navigation judgment, and other guides may also help. This test establishes neither user preference nor answer quality.

## When the index lags

[Run the drift comparison](LEARN.md#can-the-right-id-carry-the-wrong-evidence) before trusting a cache speedup. Two logical tenants have separate SQLite FTS5 rows for the same ten local guides. The benchmark removes an actual sentence from one authoritative in-memory copy while leaving headings, ID and indexed bytes intact. The direct check compares the owner first, then current membership and exact bytes. Failure returns no evidence. A relative ID comparison cannot establish those facts.

The query-only cache makes 20 searches for 40 requests but delivers no usable West hits. Partitioning costs 40 searches here because every query is distinct within each tenant. Recheck current permissions even with a partitioned key. Prefer direct lookup when current evidence is cheap to obtain.

Each phase starts with an empty cache. The timer includes top-one lookups, cache access and delivery checks. It excludes indexing, source loading, the reference run and Replay. The output is a diagnostic on shared guide text, not a latency estimate for independent customers. Both tenants and authority changes are local controls. There is no live access service, concurrent update guarantee or proof that a retrieved guide answers the question.
