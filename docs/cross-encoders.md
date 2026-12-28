# Should you rerank the shortlist?

[System map](map.md) · [Candidate retrieval](search.md) · [Repair checks](field-guide.md#verify-the-repair)

**Reranking** gives the passages on a search shortlist a second scoring pass. Before trying a new scorer, check how often the shortlist already contains **every** required passage. With the candidates fixed, that fraction is the most any ordering can cover.

For example, a boat rental desk needs the permit rule among its first two results. If the rule is third, a second pass could move it up. If it never reached the shortlist, look at how search chose the candidates.

A **bi-encoder** can score many passages cheaply because it encodes them in advance and compares the question with each stored representation. A **cross-encoder** reads the question and one passage together to score how their words relate. It repeats that calculation for each passage on the shortlist whenever a new question arrives. A shortlist of ten takes ten comparisons even if the collection holds a million passages.

## Isolate ordering from assembly

The [local example](../examples/compare.py) uses simulated lexical, dense and reranked orders. The code combines the lists, checks that reranking preserves their members and packs whole pages. It tests the effect of a different order without running a model.

The example records three hits and sets **`protect_k = 2`**. The first two results must keep the required sources. The application can still pack all three pages into the model input if they fit. That means a page in third place can reach the input even though its rank fails the check. Set both requirements before comparing runs and keep them fixed.

Inspect the [three source records](field-guide.md#try-the-case). Boat hire needs dock and permit, locker hire needs fee, and key return needs keys. The longer café notice takes 82 UTF-8 bytes, the separator 2 and the fee 31. The packer stops at the first page that will not fit. Predict which loss a change from 114 to 115 bytes can repair.

Run separately in one shell from the source root. The comparisons deliberately return HOLD (1).

```sh
export PYTHONPATH=src
work=$(mktemp -d)
python3 -ESB examples/compare.py "$work/a" --budget 114
python3 -B -m retrieval_replay replay "$work/a/changed.json" --plain
python3 -B -m retrieval_replay diagnose "$work/a/changed.json"
python3 -ESB examples/compare.py "$work/b" --budget 115
python3 -B -m retrieval_replay diagnose "$work/b/changed.json"
```

<details>
<summary>Separate the two losses</summary>

| Required support | Fusion → reranked | Observation | Next action |
| --- | --- | --- | --- |
| Dock and permit | Permit 2 → 3 | The dock stays first. All three pages fit, but the protected pair breaks at both budgets. | Inspect the ordering change. Compare with the [fusion tie](search.md#recompute-a-fusion-decision). |
| Locker fee | Fee 2 → 2 | The first page becomes a longer café notice. The fee drops from context at 114 bytes and fits at 115. | Inspect the packed input. Restoring one byte cannot fix the permit. |
| Key return | Keys 1 → 1 | Ranking and packed evidence remain intact. | Keep this control in the next run. |

At 114 bytes the candidate pool contains complete support for 3/3 questions. The first two hits cover 2/3 and the packed evidence covers 2/3, but only the key question satisfies both checks. At 115 bytes the fee fits again, bringing packed coverage to 3/3. Ranked coverage stays at 2/3 because the permit is still third. Increasing the budget for every question would spend more without clearing the hold.

</details>

Compare your diagnosis with the [rank and packing diagram](field-guide.md#two-ways-to-lose-evidence). Its starting budget is 112 bytes. Verify your rollback here under the original **114-byte** plan.

```sh
python3 -B -m retrieval_replay repair "$work/a/changed.json" "$work/a/repaired.json"
```

Expect `REPAIR VERIFIED` and exit 0. Changing the declared budget creates a different plan. The CLI trusts the recorded IDs and cannot inspect the model’s actual token sequence.

## Connect a real scorer

The following procedure belongs in your application or benchmark harness. Use [saved observations](usage.md#start-without-http) to compare the resulting orders without adding model dependencies here.

1. **Freeze the eligible pool.** Retain ordered candidate IDs, editions and original scores per query. Include a known success, an exception and a similar distractor. Keep the candidate builder identical. If the reranked arm gets extra candidates, measure that expansion separately.
2. **Construct each pair.** Use the exact query and the model’s expected document representation, including title or section path where appropriate. Preserve the mapping from each pair back to its candidate ID through batching and sorting. Reject missing, duplicate or foreign scores.
3. **Inspect what fits.** Tokenize the pair with the intended special tokens. Measure the untruncated length before applying the model’s maximum length and documented truncation strategy. Compare the decisive span with the retained token offsets. A long query or repeated heading can leave no room for an exception at the end.
4. **Order and pack.** Check score direction and output shape. Reject nonfinite values. Resolve ties consistently, for example by original rank then ID. Apply the same final packer and limit to both orders. Record packed IDs after all application-side transformations.
5. **Decide on failure behavior.** Simulate a timeout or partial batch. If the original order is an approved fallback, replay it under the same evidence checks and mark the fallback. Otherwise return an explicit unavailable result. A failed scorer is not evidence that the source is irrelevant.

### Two token limits

The reranker sees one question–passage pair at a time. The answer generator may see one template, conversation, question and several passages together. These stages can use different tokenizers and truncation rules.

For a diagnostic control, make two versions of a long passage with the exception at opposite ends. Hold the words and candidate pool fixed. Check retained tokens before interpreting any score change. If only one version includes the exception after truncation, test shorter [section-aware chunks](chunking.md) or a bounded span around the match. If both include it, investigate position sensitivity separately. Recheck the generator input even after reranking succeeds.

### Score traps

| Observation | Risk | Check |
| --- | --- | --- |
| Every score is negative | A raw logit may still give a usable order. | Check the model contract and known positive and negative pairs before introducing a threshold. |
| Two output columns | The first column may represent the negative class. | Inspect the label mapping and verify the selected class with a known pair. |
| A high score looks like confidence | A bounded score alone does not establish a probability of correctness. | Use judged data to calibrate any abstention threshold, then test on untouched cases. |
| Results change with batch size | Padding, truncation or incorrect ID alignment can change the comparison. | Score a small set singly and batched. Compare retained inputs, per-ID scores and ties. |
| The leader improves while support falls | Independent relevance scores can promote near-duplicates over a complementary clause. | Count complete sets and duplicated spans. Compare with simple deduplication before adding another model. |

The example’s lexical, dense and reranker scores are ordinal placeholders. Never blend them numerically with fusion scores. In a real system test any score combination against rank-only fusion on held-out questions.

## Decide whether to retain the stage

Report questions gained and lost at the same cutoff, complete final contexts, first-hit changes, and abstentions on unanswerable cases. Track pairs scored per query, actual pair lengths, batch wait, reranking time and end-to-end p95. For 100 queries with 20 candidates each, a complete pass scores 2,000 pairs. Batching may reduce invocations without reducing that pair count.

Compare with the original order and a cheaper intervention targeted at the observed loss. Keep the simpler route when the model cannot restore protected evidence within the agreed latency and cost limits. If the pool lacks the source, return to [search](search.md). If wording is missing despite good rankings, [inspect delivery](field-guide.md#check-the-actual-wording). Record the reversal trigger in the [decision worksheet](field-guide.md#reuse-the-worksheet).

For a model-backed implementation pattern, see [Sentence Transformers, Retrieve & Re-Rank](https://www.sbert.net/examples/sentence_transformer/applications/retrieve_rerank/README.html).
