# Design and optimize a retrieval system

A useful retrieval system gives the right person enough current evidence to complete a task. Sometimes a database lookup or a link does that best. A generated answer earns its place when the reader needs help interpreting or combining sources and can still check the result.

Start here if you have no implementation yet. For an existing service, pick a [measurement](#build-a-comparison-you-can-trust) and go straight to the [choice of intervention](#choose-the-next-experiment). [Build a local trial](#build-a-local-trial) to compare two searches. The other examples are design exercises. Replay checks supplied records. You decide which architecture to use and whether the answer is right.

[Field map](map.md) · [Run a comparison](field-guide.md) · [Check a cited claim](operations.md#trace-a-fee-to-the-exact-lines)

## Start from a decision

Write down one real question, who may ask it, what action follows, the source that settles it and how long the answer stays valid. Add an exception, a case with no answer and a reader who must not see the source. Those cases give you a first design review.

| Workload | Start with | What could justify more? |
|---|---|---|
| A technician needs the current part specification | Exact part ID, revision and a link to the approved sheet | Technicians describe symptoms without the part name. Test lexical search and a semantic route on those requests. |
| A support team applies a returns policy | Search sections by product, region and effective date. Show the rule with its exceptions. | Questions use different language from the handbook. Compare dense and hybrid search. Add synthesis if reading several sections still slows resolution. |
| An analyst traces a dependency through several systems | Resolve stable keys and use a bounded join. Keep each source's permissions. | Relationships vary in type and depth. Compare [traversal](paths.md#when-traversal-earns-its-cost) with the join on the same questions. |
| An engineer compares incidents across repositories | Ask each authorized source for a small candidate set. Retain origin, revision and freshness. | Test routing if most queries need one source. If several are essential, define what a partial outage lets you report. |

For a first handbook service, separate the work done on updates from the work done on each request.

1. **On update**, extract headings, table units and exceptions with their source spans. Assign revision and access scope. Start with [section boundaries](chunking.md), index the text and test one update and one deletion.
2. **On request**, bind the reader and effective date. Search the eligible material, retain the ranked candidates, then select passages under the actual input budget. Show the source and preserve the conditions that govern the answer.
3. **On review**, compare the approved wording with the indexed passage, selected text, actual request and displayed claim. Use synthetic captures for practice. In a real service, restrict retention and access to sensitive traces.

Before introducing a model, time a reader using the source links alone. A good answer might save reading time but create more verification work. Include both in your comparison.

## Build a comparison you can trust

Choose an outcome such as correctly resolved cases per eligible question, with a stated maximum delay and cost. Decide which failures block rollout regardless of the average. One unauthorized disclosure is enough to stop this example.

- Write reference claims and acceptable evidence spans before looking at ranks. Pool previously unseen passages from competing runs for [blind review](operations.md#rejudge-a-new-source-before-comparing-ranks). Keep the original judgments.
- Separate common lookups, paraphrases, exceptions, multi-source requests, stale or denied material and legitimate refusals. Keep near-duplicates and revisions together when you split cases. Develop on one set and confirm the selected recipe once on fresh cases.
- Replay the same questions with the same permissions, dates and budgets. Record gains and losses by question and slice. Use repeated paired runs for variable generation. Treat small differences as uncertain until they survive a fresh comparison.

Use the [metric guide](operations.md#design-the-comparison) to choose a diagnostic. At a fixed depth, recall asks how much relevant material you found. Complete evidence asks whether **all** necessary facts are together. A model can still misapply a rule after receiving every line. Track answer correctness, citation support and refusal separately.

## Choose the next experiment

| What you want to improve | Change first | Hold fixed and inspect |
|---|---|---|
| Correct units in table answers | [Follow a cell and its heading](chunking.md#where-did-the-unit-disappear) before changing the reader. | Same page, ranked ID and budget. Move whole columns as a control. |
| Coverage of facts split across sections | [Change size, then overlap](chunking.md#tune-size-first-then-overlap). Try returning a parent section for a precise child hit. | Source spans and final token budget. Watch for repetitive text crowding out the exception. |
| Recall for model numbers and paraphrases | Compare BM25 with dense retrieval, then [reciprocal rank fusion](search.md#recompute-a-fusion-decision). | Same total candidate allowance. Count what each route uniquely contributes. |
| Vector search quality at scale | Compare [approximate and exact neighbors](search.md#is-approximation-losing-neighbors) for one embedding model. | Keep vectors fixed. Increase search effort before attributing an index miss to the encoder. |
| Precision at a short cutoff | Rerank one frozen pool with a [cross-encoder](cross-encoders.md). | The reranker can only reorder its inputs. Inspect truncation, newly lost hits and extra latency. |
| Multi-part questions | [Split a query](query-planning.md#choose-a-plan-for-the-missing-fact) or route a structured subquestion to a lookup. | Reapply scope on each call. Count all calls including retries and planning. |
| Useful evidence per token | Remove repeated passages, preserve exceptions and test order changes. | Compare the exact final requests. Check which facts disappear at a smaller budget. |
| Speed and cost | Try a cheaper route on easy cases, batching or scoped caching. | Measure end-to-end tail latency under realistic load, cold and warm. Invalidate stale rights and revisions. A faster wrong answer loses. |

Once you have a useful change, remove it once. If the gain survives removal, look for another cause before paying to operate that stage.

## Build a local trial

A ferry passenger asks for a **cycle ticket**. They need the price and the booking rule for a bicycle. A second passenger needs the gate closing time. The [three short pages](../examples/ferry.json) are the whole collection for this exercise.

Read the pages first. Which ones would a literal word search find? Compare it with a search that also looks up *bicycle* for *cycle*. Keep the first two hits. Require complete evidence on both questions and allow three searches per route across the batch. **Would you spend the third search?** Predict what happens at a limit of two.

From a clean source checkout on Linux with Python 3.12, run the [trial](../examples/trial.py) offline. Use a fresh output name each time. If the trial fails, stop before replaying a file.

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

### Try your own questions

Copy the ferry file and replace the pages with short texts the reader may access. Give each page a distinct ID. List the questions, each with a unique ID, its text and the page IDs required together. Set `k` large enough for each required set. Add a one-word alias in lowercase for a phrase people express differently, or use `{}` as a control. Choose limits before inspecting results.

The baseline counts distinct matching words. Expansion runs one more search per question if aliases add new words. It adds the scores before cutting the list to `k`. Both routes omit zero scores and break ties by page ID in ascending order. Required IDs are used only for scoring the results.

- **Complete** counts questions with every declared required ID in the top `k`. It tells you nothing about unjudged pages or answer correctness.
- **Calls** counts local searches. Both routes run even if a limit rules one out. Measure latency and cost separately.
- **TRIAL** requires a net gain in complete questions, both limits met and no protected loss, including a lost correct first hit. Otherwise keep a qualifying baseline or hold both. A completed comparison exits 0 even on `HOLD`. Invalid input or an existing output file exits 2.

As a check, add `"gate": "ticket"` to the alias map and allow four calls. The new tie puts `fare` ahead of `gate`. Both required sets still fit, but the second passenger loses a correct first hit. Replay holds the change. Remove that alias and try again with a fresh file.

Before rollout, test the selected recipe on held-out questions. Check permissions, [what reached the model](field-guide.md#catch-a-loss-after-ranking) and [the answer against the source](operations.md#trace-a-fee-to-the-exact-lines). This trial captures rankings only.

## Pick a recipe under constraints

A fictional team has a 400 ms limit at the 95th percentile and a $3 budget per 100 questions. It requires both policy exceptions to survive. On 100 paired development questions, each candidate is compared with the lexical baseline. Cost includes search and generation.

| Recipe | Correct resolutions | Gains / losses | p95 | Cost | Exceptions correct |
|---|---:|---:|---:|---:|---:|
| Lexical | 78 | — | 180 ms | $1.20 | 2/2 |
| Hybrid | 84 | 9 / 3 | 290 ms | $2.00 | 2/2 |
| Hybrid with reranking | 87 | 12 / 3 | 460 ms | $2.90 | 2/2 |
| Shorter prompt | 84 | 10 / 4 | 230 ms | $1.50 | 1/2 |

Which recipe deserves the next test? What changes if the delay limit is 500 ms? What if you lack the exception records?

<details>
<summary>Compare the eligible choices</summary>

Hybrid and lexical meet the original limits. Hybrid gains six net resolutions at $0.80 extra per 100 questions. Inspect the three losses and decide whether the improvement is worth the additional cost. At 500 ms, reranking becomes eligible. It adds three net resolutions over hybrid for another $0.90. You still need their question IDs to tell which cases changed between those two recipes.

The shorter prompt loses a required exception. Missing exception records leave eligibility unresolved. Keep the known baseline while you obtain them. These observations nominate a recipe for a held-out test. They do not predict performance on a different corpus.

</details>

## Carry the design into service

Save a recipe with source and judgment revisions, chunk rules, encoder and index versions, filters, route and depth, reranker, prompt budget, model and evaluation window. For a larger search, bound configurations, total calls and cost in advance. Discard infeasible choices first. Keep tradeoffs visible when one recipe is cheaper and another resolves more cases.

Run the selected version alongside the current one on permitted traffic before exposing answers. Compare cohorts, error rates, tail delay and cost per correct resolution. Test [index rollback](search.md#migrate-embeddings-and-indexes) and [withdrawal](operations.md#check-both-readers-after-a-withdrawal) before expanding. If an answer triggers an action, hand the approved evidence and remaining uncertainty to the action owner. Permission to read a policy grants no right to execute it.

[Return to the field map](map.md) · [Verify a repair](field-guide.md#verify-the-repair)
