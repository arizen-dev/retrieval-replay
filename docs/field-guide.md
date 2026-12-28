# Should this retrieval change ship?

[System map](map.md) · [First offline run](../README.md#first-offline-run) · [CLI and capture format](usage.md) · [Decision worksheet](#reuse-the-worksheet)

To review a search change, compare the two runs one question at a time. Check where each required source ranked and whether the app included it in the request it prepared for the model. A gain on one question can hide a loss on another, even when the overall score stays the same.

The offline exercises use invented records. To review your own system, bring the approved sources, permissions, expected results and saved runs.

| Practitioner question | First comparison |
| --- | --- |
| Did the same score hide a new failure? | [Compare question IDs and final inputs](#same-score-different-questions) |
| The page exists. Can this reader find it? | [Trace the source, index and permissions](#trace-the-system) |
| Does reranking help on the same candidates? | [Hold the pool and byte limit fixed](#try-the-case) |
| Is the second passage still in the request? | [Inspect the packed bytes](#inspect-the-packed-bytes) |
| Do I need a graph? | [Start with an authorized join](#when-a-single-page-cannot-answer) and [capture both routes](#connect-your-retriever) |
| What would reverse a release decision? | [Compare losses and costs](#evaluate-a-release), then [record the decision](#reuse-the-worksheet) |

**Lab setup.** Run commands separately from the source root on Linux with CPython 3.12. A deliberate HOLD exits 1. Use a shell without automatic exit on errors. The local examples need no model. The optional Haystack and HTTP routes require your own environment.

[Five-page window](#protect-a-five-page-context) · [Final context](#catch-a-loss-after-ranking) · [HTML report](#find-the-missing-page) · [Replay and repair](#inspect-and-replay)

Start with the [worked delivery example](#same-score-different-questions) if you’re new to ranked results. [Review a new capture](#review-a-new-capture) without the answer key.

## Same score, different questions

A driver needs the gate rule and its exception for a night delivery (`night`). The other two questions are “Where do I return a delivery?” (`returns`) and “What is the delivery fee?” (`fee`). Both runs cover two of three questions in the first two positions. A colleague says the exception is back at rank two in a proposed repair. What would you need to see before accepting it?

From the source root on Linux with Python 3.12, run these lines in one shell. The [example](../examples/swap.py) writes four synthetic observations with a common plan and baseline. It simulates the final inputs. No search engine or generator runs.

```sh
export PYTHONPATH=src
work=$(mktemp -d)
python3 -ESB examples/swap.py "$work/delivery"
python3 -m json.tool "$work/delivery/switch.json"
```

**Make the call first.** List the questions covered on each side. Count a question only when all required IDs occur in the first two hits. Separately check all required IDs against the recorded final context. Inspect the Night row in the other three files. For each, write **accept, hold or seek evidence**, the next observation that could change your decision and who can supply it. Leave an unobserved input unknown.

<details>
<summary>Run the checks and compare decisions</summary>

Run each line separately. Expected holds and missing observations have nonzero exits.

```sh
python3 -B -m retrieval_replay replay "$work/delivery/switch.json" --plain
python3 -B -m retrieval_replay diagnose "$work/delivery/switch.json"
python3 -B -m retrieval_replay repair "$work/delivery/switch.json" "$work/delivery/restore.json"
python3 -B -m retrieval_replay diagnose "$work/delivery/clip.json"
python3 -B -m retrieval_replay replay "$work/delivery/unknown.json"
```

| After capture | Complete in top two | Night IDs in context | Decision and next check |
| --- | --- | --- | --- |
| Switch | Returns and Fee, 2/3 | gate | HOLD (1). The desk moves from third to first. The exception falls from second to third. Restore Night while keeping the Returns gain. |
| Restore | All three, 3/3 | gate and exception | REPAIR VERIFIED and PASS (0). The same baseline and plan now pass. Check the actual wording and cited claims separately. |
| Clip | All three, 3/3 | gate | HOLD (1). The captured input omits the exception despite restored ranks. Inspect assembly and replay with both passages. |
| Unknown | All three, 3/3 | Unobserved | INCONCLUSIVE (2). Ask the capture owner to recover the final observation before diagnosing a loss. |

The baseline covered **Night and Fee**. After the switch, first-hit coverage rose from 2/3 to 3/3. The gate rule still ranked first, so that measure missed the loss of the exception. The overall count of questions covered in the first two positions also hid the loss.

The restored, clipped and unknown cases have identical rankings. They differ only in what the app recorded for Night at the final handoff. An empty list means the app observed an empty input. If the field is absent, delivery remains unresolved.

</details>

To test a physical limit, [inspect the packed bytes](#inspect-the-packed-bytes). To check whether a retained ID hides an edited clause, [compare the wording](#check-the-actual-wording).

## Review a new capture

**When can a school group enter the museum on Friday?** The approved visitor guide says “Doors open at 10.” Its school notice says “Friday school groups enter at 9.” Both sources are required, in the first two results and in the evidence supplied to the model. The exact hour matters.

The working run ranks `doors` first and `school` second. The app copies both approved lines into the model input and reads each ID from its bracketed header. Use that run as the baseline for A through D.

**What Replay sees.** The plan requires both IDs in the top two and in the recorded input. Replay gets the plan, the ranked IDs and, when there is a recording, the IDs read from its headers. If the recording is missing, the app omits the input list. An observed empty input gives an empty list.

**What you can check.** You also have the approved wording and the recorded lines below, when available. Replay never receives the passage text in this exercise. Check which headers survived and which hour the school line gives.

| Capture | Ranked IDs | Recorded model input |
| --- | --- | --- |
| A | doors, school | `[doors] Doors open at 10.`<br>`[school] Friday school groups enter at 8.` |
| B | doors, school | Unobserved (no recording available) |
| C | doors, school | `[doors] Doors open at 10.` |
| D | doors, school | `[doors] Doors open at 10.`<br>`[school] Friday school groups enter at 9.` |

**Predict before checking.** A teammate would approve every run whose top two IDs match the working run. For each letter, write their decision, Replay’s likely verdict and your own release decision. Mark the first observable difference and the smallest change or additional observation you need. Can D verify a fix for both A and C? Use the [worksheet](#reuse-the-worksheet).

<details>
<summary>Build the captures and check the IDs and words separately</summary>

Run these blocks from the source root in one interactive shell without `set -e`. Some checks deliberately exit nonzero. The four alternatives share a baseline. `None` means the recording is missing. No model runs.

```sh
export PYTHONPATH=src
work=$(mktemp -d)
python3 -ESB - "$work" <<'PY'
import json, sys
from pathlib import Path

out = Path(sys.argv[1])
hits = ["doors", "school"]
required = ["doors", "school"]
plan = {
    "k": 2, "protect_k": 2,
    "allowed": {side: hits for side in ("before", "after")},
    "questions": [{"id": "visit", "text": "When can a school group enter on Friday?",
                   "valid": {"before": required, "after": required},
                   "match": "all", "require_context": True}],
}
source = "[doors] Doors open at 10.\n[school] Friday school groups enter at 9."

def record(text):
    row = {"hits": hits}
    if text is not None:
        row["context_ids"] = [line.split()[0][1:-1] for line in text.splitlines()]
    return {"visit": row}

print("Before", hits, repr(source))
for name, text in [("A", source.replace("at 9.", "at 8.")),
                   ("B", None), ("C", source.splitlines()[0]), ("D", source)]:
    pair = {"plan": plan, "before": record(source), "after": record(text)}
    (out / (name + ".json")).write_text(json.dumps(pair))
    if text is not None:
        (out / (name + ".txt")).write_bytes(text.encode())
    print(name, pair["after"]["visit"], repr(text))
PY
```

Run in the same shell. The ordinary rank check below compares the complete two-item lists. The byte check uses the approved lines written out independently. Replay’s plain checklist also checks required context, so it is stronger than the rank check alone.

```sh
python3 -ESB - "$work" <<'PY'
import json, sys
from pathlib import Path

root = Path(sys.argv[1])
approved = b"[doors] Doors open at 10.\n[school] Friday school groups enter at 9."
for name in "ABCD":
    pair = json.loads((root / (name + ".json")).read_text())
    same = pair["before"]["visit"]["hits"] == pair["after"]["visit"]["hits"]
    path = root / (name + ".txt")
    exact = path.read_bytes() == approved if path.exists() else "unknown"
    print(name, "same ranks", same, "exact wording", exact)
PY
python3 -B -m retrieval_replay replay "$work/A.json" --plain
python3 -B -m retrieval_replay replay "$work/B.json" --plain
python3 -B -m retrieval_replay replay "$work/C.json" --plain
python3 -B -m retrieval_replay replay "$work/D.json" --plain
python3 -B -m retrieval_replay diagnose "$work/C.json"
python3 -B -m retrieval_replay repair "$work/C.json" "$work/D.json"
```

| Run | Same ranks | Replay | Exact input | Review decision |
| --- | --- | --- | --- | --- |
| A | Yes | PASS (0) | No | Hold. Both headers survive, but the school line says 8. Compare the indexed copy with the approved notice and the final text to locate the edit. |
| B | Yes | INCONCLUSIVE (2) | Unknown | Recover the handoff recording. An observed empty input would prove absence. |
| C | Yes | HOLD (1) | No | The school page ranks second but its line is absent. Restore the second line in assembly and keep the ranking fixed. |
| D | Yes | PASS (0) | Yes | Working control. Both approved lines survive. Replay verifies it as a repair for C using the original baseline and plan. |

**Change one thing.** Restore the school hour from 8 to 9, keeping both IDs. That takes A to D. Will the same repair command certify this correction?

```sh
python3 -B -m retrieval_replay repair "$work/A.json" "$work/D.json"
```

It exits 2. A already passed the ID checks, so there was no recorded ID loss to repair. Use the independent wording comparison above to confirm that D restores the approved hour. For C to D, the missing ID returns and Replay prints `REPAIR VERIFIED` with exit 0.

The first observed gap in C lies between ranking and the recorded input. The recording alone cannot tell you whether a filter or a size limit caused it. A needs a separate wording check even after an ID-based PASS. This exercise compares fixed synthetic lines exactly. It cannot assess paraphrases or the answer a model gives.

</details>

## Try the case

Would you keep a new reranker? This example computes reciprocal rank fusion and packs whole pages. It simulates the lexical, dense and reranked orders.

From the source root on Linux with Python 3.12, run each line in the same shell. The generator requires a new directory. Some checks deliberately exit nonzero, so use an interactive shell without `set -e`.

```sh
export PYTHONPATH=src
work=$(mktemp -d)
python3 -ESB examples/compare.py "$work/base" --budget 112
python3 -m json.tool "$work/base/changed.json"
```

**Decide before running the checker.** A boat hire answer needs both the dock and permit instructions. A locker question needs the fee. The third question needs the key return location. Protect the first two positions and the final packed evidence independently. All three candidates are recorded. The packer stops at the first page that would exceed 112 UTF-8 bytes, counting two line feeds between pages.

1. For each question, write down the required IDs, their positions on both sides and which ones reached context. Which change would a first-hit check miss?
2. Predict which rows would change at 114 and 115 bytes. Would either budget alone justify accepting the reranker?
3. Pick one reversible intervention. Name what must remain fixed to call it a repair.

<details>
<summary>Check your decision against the captures</summary>

```sh
python3 -B -m retrieval_replay diagnose "$work/base/changed.json"
python3 -B -m retrieval_replay replay "$work/base/changed.json" --plain
```

Both return **HOLD (1)**. The detailed view shows recorded orders and context. The plain checklist checks the same validated inputs independently. Agreement cannot establish that the capture is truthful.

| Question | Hybrid → reranked | What changed at 112 bytes |
| --- | --- | --- |
| Boat hire (`rank`) | dock, permit, weather → dock, weather, permit | Permit falls from 2 to 3. All three still fit in context. |
| Locker fee (`pack`) | bike, fee, hours → hours, fee, bike | Fee stays second. Context changes from bike and fee to hours alone. |
| Key return (`stable`) | keys, bus, map on both sides | All three fit. The control stays covered. |

The boat row prints `rank 1 -> 1` because that field tracks the first matching ID. Read the lost-ID line for the second requirement. The locker row prints `rank 2 -> 2`. Inspect the actual blocks in [compare.py](../examples/compare.py) before changing retrieval.

```sh
python3 -ESB examples/compare.py "$work/b114" --budget 114
python3 -ESB examples/compare.py "$work/b115" --budget 115
python3 -B -m retrieval_replay diagnose "$work/b114/changed.json"
python3 -B -m retrieval_replay diagnose "$work/b115/changed.json"
```

The café notice takes 82 bytes, the separator 2 and the fee 31. Together they occupy 112 characters but **115 bytes**. At 114 the fee is absent. At 115 it fits exactly. Both runs still hold because the permit remains third. Increasing the budget changes the experiment and leaves the ranking loss unresolved.

</details>

## Two ways to lose evidence

**A page can fall below the ranking cutoff and still fit in the input.** Read each example from the three ranked hits down to the simulated input. The first two positions are a check on ranking. The packer can read all three hits.

<img src="figures/evidence.png" width="340" alt="The locker fee is second but absent from the packed input. The permit falls to third but remains in the input.">

[Figure source (D2)](figures/evidence.d2) · [Open full size](figures/evidence.png) · [Run the comparison](#try-the-case)

At 112 bytes, the 82-byte hours notice leaves 30 bytes. The separator and fee need 33. At 115 bytes the fee fits, but the boat permit stays third. Only the key return passes both checks at 112 bytes. Hold the change. To verify the rollback, return to the original budget and baseline. The [example](../examples/compare.py) records IDs and simulates inputs. It cannot establish what a real model received.

## Verify the repair

Start with a reproduced HOLD. If the IDs already pass but the wording is wrong, [verify the corrected text independently](#review-a-new-capture). If the capture is missing, recover it first.

Use the same shell as the [boat hire exercise](#try-the-case). Generate `$work/base` in its first block and `$work/b115` inside the reveal before testing the budget declaration.

The example rolls back the reranker and packs the original fusion order under the original limit. Keep the candidate pool, questions, baseline, requirements and budget fixed. Run the controls separately.

```sh
python3 -B -m retrieval_replay repair "$work/base/changed.json" "$work/base/repaired.json"
python3 -B -m retrieval_replay replay "$work/base/missing.json"
python3 -B -m retrieval_replay replay "$work/base/negative.json"
python3 -B -m retrieval_replay repair "$work/base/changed.json" "$work/base/negative.json"
```

| Check | Expected result | Decision |
| --- | --- | --- |
| Same-plan rollback | REPAIR VERIFIED and PASS (0), context checked for 3/3 | Both losses cleared. The fee still ranks second. |
| Repaired data with one after-context observation removed | INCONCLUSIVE (2) | Restore capture. An observed empty list would be evidence of absence. |
| Negative control alone | PASS (0) | This comparison has a different baseline. |
| Negative as a repair | INCONCLUSIVE (2), baseline changed | Reject the substitution. Keep the original capture. |

To test the budget declaration, use the 115-byte export from the exercise. Expect `INCONCLUSIVE` (2) with `plan changed`.

```sh
python3 -B -m retrieval_replay repair "$work/base/changed.json" "$work/b115/repaired.json"
```

The optional plan field `context_budget_bytes` pins the declared byte limit for [repair](../src/retrieval_replay/cli.py). A repaired export declaring 115 cannot verify a held comparison declaring 112. The CLI compares declarations and ID lists. It cannot measure the payload, detect a false declaration or prove that a reader received those bytes. Without this field, retain and check budget settings separately.

## Trace the system

[Compare pipeline shapes](map.md#choose-a-baseline) when choosing a design. [Start with the symptom](map.md#diagnose-a-failure) when investigating an incident.

Choose the cheapest check that can distinguish two plausible causes. As you change one thing at a time, repeat the check with a known-good query and one that should be refused.

| Boundary | What goes in and comes out | Symptom and first check | Intervention and stop |
| --- | --- | --- | --- |
| Source → index | Approved revisions and deletion events → searchable chunks with parent, revision and span | Old fee appears. Fetch the exact source revision and compare it with the indexed body. | Repair ingestion or rebuild the affected edition. Check deletion across indexes and caches before changing rankers. |
| Reader → permitted pool | Identity, tenant, time and policy → eligible IDs | A restricted page surfaces. Repeat with a revoked reader and a warm cache. | Stop exposure. Enforce scope before candidate access and recheck live authority at delivery where required. |
| Question → candidates | Original text, identifiers and filters → ordered results per retriever | A required document is absent everywhere. Try exact ID lookup under the same reader. | If lookup fails, inspect scope and ingestion. Otherwise compare lexical and dense recall before adding a stage. |
| Candidates → final order | Source lists → fused pool → ranked hits | A required ID survives fusion but falls below the window. | Replay the same pool without reranking. Retain the simpler order if it meets the target. |
| Hits → request | Ordered blocks and template → actual model input | Ranks look right but a passage is missing. Measure the final serialized request. | Check separators, headers, clipping and reserved output space. Restore the smallest complete evidence set and retest. |
| Request → response | Permitted evidence → claims, citations or refusal | The exception reached the reader but the answer ignores it. | Check each claim against its cited span. Test refusal on insufficient or conflicting evidence. Escalate unsupported claims separately. |

**Prepare the source before choosing an index.** Keep headings with paragraphs and table headers with rows. Preserve units, exceptions and effective dates. Check a sample against the original rendering. Split long sections at meaningful boundaries and deduplicate overlapping spans before packing. Keep distinct edition IDs. A stable ID can conceal a revised body or a truncated passage. Where permitted, compare a trusted digest of the approved bytes with one computed at the final handoff. A matching digest says nothing about current access.

**Choose a retrieval route.** For product codes and named clauses, start with a sparse lexical baseline such as BM25. For paraphrases, compare a dense embedding index on the same permitted snapshot. Check that the query and document encoders are compatible. If the two lists rescue different misses, try hybrid fusion. If they miss the same documents, investigate preparation or query scope first. Log a query rewrite separately and keep the original as a control so a dropped negation or identifier is visible.

In the [boat hire example](#try-the-case) each list contributes `1 / (60 + rank)` using one-based ranks. Add contributions by ID, then break ties by ID. For boat hire, dock scores `2/61`. Permit and weather each score `1/62 + 1/63`, so permit wins the tie. The other stage scores are simulated order indicators. A real cross-encoder would score each question and candidate together. It adds work per candidate and cannot rescue a missing candidate. Compare it with fusion on exactly the same pool.

### When a single page cannot answer

For an order and its amendment, try an authorized join on order ID and applicable version first. For variable dependencies, follow a bounded second hop from an observed reference, checking scope again. Record each supporting edge. Verify that every required branch fits, even if one route already reaches the right destination. Avoid expansion when a direct lookup supplies all evidence or the links are unreliable.

**Choose a packing policy.** Prefix packing preserves order. Skipping a large page may fit more later pages but can discard the governing rule. Compare both on complete evidence per question at the same limit. For a token budget, encode the assembled request with the target tokenizer and actual template, including the question and special tokens. Byte counts cannot predict that limit. Capture only complete passage IDs after the final transformation.

### Inspect the packed bytes

Does fitting more passages restore the answer’s support?

Try [the packing exercise](../examples/packing.py). Each question has the same ranked passages under both policies. The 112-byte limit covers the evidence block, including each bracketed ID and one newline between passages. Inspect the exact bytes that would go into the request. Predict which questions retain **all** required passages before running the checks.

```sh
export PYTHONPATH=src
work=$(mktemp -d)
python3 -ESB examples/packing.py "$work/pairs"
cat "$work/pairs/skip-gifts.txt"
python3 -B -m retrieval_replay replay "$work/pairs/prefix.json" --plain
python3 -B -m retrieval_replay replay "$work/pairs/skip.json" --plain
python3 -B -m retrieval_replay diagnose "$work/pairs/skip.json"
```

Run each check separately. All three deliberately return HOLD (1).

<details>
<summary>Compare the text with the required sources</summary>

The rankings cover all three questions. Stopping at the first overflow leaves only the parcel question complete. Skipping adds the engraved-item exception and keeps the parcel answer intact. Coverage rises from 1/3 to 2/3.

The gift question still fails. Its 100-byte block contains opening hours and “Gifts are exempt.” What are gifts exempt from? The rule and exception together would fit in 101 bytes. Putting them first tests whether the budget is sufficient when the required passages are already known. It does not show how to discover that order. Both policies spent 75 bytes on the hours first. Inspect the order before increasing the limit. Skipping retained every passage in the prefix here. It never recovered the refund rule.

These files show the evidence block only. The CLI trusts the recorded IDs. It cannot verify later edits or how a model would answer.

</details>

## Connect your retriever

1. Freeze one reader and two snapshots. Write a [plan](usage.md#prepare-the-plan) before inspecting candidate results. Use `match: all` for complementary sources, `any` for interchangeable editions and empty valid lists on both sides for an expected refusal. Use `k` for capture depth and `protect_k` for the protected prefix. Set `require_context` when you can observe the assembled input.
2. Export two maps keyed by question ID. Each row has ordered `hits`, optional named `stages` of ID and score pairs, and `context_ids` when requested. Preserve list order and scope IDs to the correct question and edition. Check per-question membership before export because the plan allowlist spans a whole side. Keep private captures local.
3. Follow [Start without HTTP](usage.md#start-without-http) for runnable sample maps. With your own files in the source root, run one line at a time in the same shell. Stop if the plan is invalid, the export fails or no new file appears. A recorded HOLD can be inspected. Never substitute a file from an earlier run.

```sh
export PYTHONPATH=src
work=$(mktemp -d)
python3 -B -m retrieval_replay plan plan.json
python3 -B -m retrieval_replay pair plan.json before.json after.json --export "$work/recorded.json"
test -s "$work/recorded.json" && python3 -B -m retrieval_replay diagnose "$work/recorded.json"
```

A pair can PASS with unchanged IDs even when the clause changed. [Check the actual wording](#check-the-actual-wording). If the clause must match byte for byte, run `cmp -s approved.txt captured.txt` on your local copies. Exit 0 means equal bytes. Exit 1 means different bytes, so hold the change. Missing or unreadable input is inconclusive (exit 2).

If you need live capture, [connect two trusted local test endpoints](usage.md#capture-and-review). A service can log or forward requests. Enforce permissions there. Replay can flag a returned forbidden ID only after exposure. For a real local BM25 index, the optional [Haystack example](usage.md#haystack-example) removes a page and restores it. Its [context variant](usage.md#verify-the-assembled-context) keeps ranks fixed and changes a character budget.

## Evaluate a release

Use one row per question. For the [boat hire and locker comparison](#try-the-case) at 112 bytes, the required sets have sizes 2, 1 and 1. The top two contain 2, 1 and 1 required IDs before, then 1, 1 and 1 after. Count each question equally.

| Measure | Hybrid | Reranked |
| --- | --- | --- |
| First hit belongs to the required set | 2/3 | 2/3 |
| All required IDs in top two | 3/3 | 2/3 |
| All required IDs in captured context | 3/3 | 2/3 |
| Mean recall at two, required fraction per question | (1 + 1 + 1) / 3 = 1 | (½ + 1 + 1) / 3 = 5/6 |
| Mean precision at two, relevant hits per two slots | (1 + ½ + ½) / 3 = 2/3 | (½ + ½ + ½) / 3 = 1/2 |

The last two measures are hand calculations. The two 2/3 coverage results miss different questions. Only one of three still meets both requirements. Report gained and lost question IDs separately. For refusals, count correct empty returns over expected refusals and false refusals over answerable questions. This case has zero expected refusals, so refusal performance is unknown. A missing capture is a separate observation gap.

**Before rollout**, freeze judgments and keep related questions and source versions together when separating development from held-out evaluation. Include rare exceptions, changed editions and revoked readers. Tune on development only. On untouched cases compare the same readers, workload and budgets. Report missing observations, paired losses and uncertainty for small slices. Review generated answers separately for supported claims, citation accuracy and appropriate abstention.

**During rollout**, record end-to-end median and p95 latency, stage timings, actual calls including retries and cost per supported answer. Divide total measured spend, including failures, by the number of supported answers. With zero supported answers, leave that ratio undefined. Measure cold and warm caches separately. Track source freshness, deletion lag, capture gaps and refusal rates by release. Keep raw text out of routine logs.

Set thresholds and an owner before a limited rollout. Stop on unauthorized exposure. Pause when required observations disappear. For a reproducible loss, restore the last authorized configuration, verify against the frozen baseline and recheck current permissions. Never restore revoked access with an old index. The CLI makes no deployment changes.

## Reuse the worksheet

**Transfer drill.** A new handbook keeps its ID. Both runs return the same two IDs and the same citations. A user reports an obsolete fee. Before reading the check below, write the smallest observation that distinguishes stale indexing, clipped context and an unsupported generated answer. Decide what would make you stop.

<details>
<summary>Compare your investigation</summary>

Check the approved edition against the indexed span, then the actual delivered span, then the cited claim. A stale index calls for refresh. An intact index with missing bytes points to assembly. If both spans match, inspect the generated answer and citation. With only IDs, leave the cause open. Repeat with a permitted control and a revoked reader before resuming.

</details>

Copy this record for the next change. For each disputed claim, record references so the passages can stay in their approved location. Mark any passage you could not inspect as unknown.

```text
Decision, owner and observation that would reverse the call
Reader, tenant, source revisions, deletion watermark
Query slice, held-out split and independent requirements
Baseline and candidate, one changed variable
Capture k, protected prefix, packing rule, unit and budget
Required IDs, ranked positions, final context, missing observations
Approved passage reference (source revision and span)
Indexed passage reference (index version, chunk and span)
Passage actually delivered to the model (request reference and span)
Cited claim (answer reference, claim and cited span)
First observed difference, or cause unknown if only IDs are available
Questions gained, lost and unchanged, refusal and citation checks
Latency, attempts, spend and denominators
Smallest discriminating check and observed result
Rollback target, same-plan repair evidence, remaining uncertainty
```

## Check the actual wording

Two editions can have the same ID, rank and byte length. From the source root, try this application-side check.

```sh
PYTHONPATH=src python3 -B examples/edition.py
```

For each of two orders the ID comparison passes. Replacing **30 days** with **90 days** in the captured clause leaves that verdict unchanged. The separate wording check holds the change. Missing text yields UNKNOWN and restoring the approved clause passes. This exact comparison works for a fixed required clause. It cannot judge paraphrases. Have the policy owner supply the approved revision independently. Use a new source ID for an authorized revision.

## Protect a five-page context

The first hit can stay the same while an answer loses its source. In [this synthetic export](../examples/window.json), the application reads five pages. Page `d` falls from fourth to sixth.

```sh
PYTHONPATH=src python3 -B -m retrieval_replay replay examples/window.json
PYTHONPATH=src python3 -B -m retrieval_replay replay examples/window.json --plain
```

Both commands return `HOLD` (exit 1). The detailed report shows `rank 4 -> 6`. Use `k` for the number of results to capture and `protect_k` for the length of the ranked prefix to protect. Without `protect_k`, only first place and refusal behavior are protected. Adding a window keeps those checks in force.

## Catch a loss after ranking

A returns rule and its exception still rank first and second. The new input lists only the rule. Can you tell whether the exception ran out of space? Compare the [recorded inputs](../examples/context.json) with both checks.

```sh
PYTHONPATH=src python3 -B -m retrieval_replay diagnose examples/context.json
PYTHONPATH=src python3 -B -m retrieval_replay replay examples/context.json --plain
```

Both return HOLD (1). Ranked coverage stays 1/1. The recorded context lacks `exception`. The IDs alone cannot tell you whether a size limit or a filter removed it. Set `require_context` to true per question and record `context_ids` after assembling the final request. A missing or null list gives INCONCLUSIVE (2). An observed empty list shows that neither required source made it, so HOLD (1). [Reproduce the loss and repair with Haystack](usage.md#verify-the-assembled-context).

## Find the missing page

The [handover example](../examples/handover.json) needs **both** a handbook and a permit. The handbook stays first. The permit appears among candidates but disappears from the two pages given to the application. The share of questions with a valid first hit rises from 1/2 to 2/2 while complete two-page coverage falls from 2/2 to 1/2. Check the filter or reranker before changing the index. Stage names carry no ordering information. A trace alone cannot identify the cause.

```sh
review=$(mktemp -d)
PYTHONPATH=src python3 -B -m retrieval_replay report examples/handover.json "$review/evidence"
PYTHONPATH=src python3 -B -m retrieval_replay verify examples/handover.json "$review/evidence"
```

Open `index.html` inside the new evidence directory. Compare it with `cases.csv` and `report.json`. Both commands exit **1** because the evidence still shows a loss. `VERIFIED | HOLD` means the report reproduced exactly and the change remains blocked. Only run these commands against trusted synthetic inputs.

## Inspect and replay

**HOLD the original change.** A first-place gain on the locker question hides a first-place loss on the badge question. The rule protects each question separately.

| Required source | Before | Change | Repair |
| --- | --- | --- | --- |
| Current badge guide | 1st (`badge-v1`) | 2nd (`badge-v2`) | 1st (`badge-v2`) |
| Locker deposit | 2nd | 1st | 1st |
| Correct first results | 1/2 | 1/2 | 2/2 |

The repair restores the current guide to first place and keeps the locker gain. [Inspect the saved orders](../src/retrieval_replay/demo.py). This example tests ranking only.

Run the lines separately in the same shell. The export creates a new file under a temporary directory. Discard that directory to undo it.

```sh
out=$(mktemp -d)
PYTHONPATH=src python3 -B -m retrieval_replay demo --export "$out/change.json"
PYTHONPATH=src python3 -B -m retrieval_replay inspect "$out/change.json"
PYTHONPATH=src python3 -B -m retrieval_replay replay "$out/change.json" --plain
PYTHONPATH=src python3 -B -m retrieval_replay demo missing
PYTHONPATH=src python3 -B -m retrieval_replay replay "$out/change.json"
PYTHONPATH=src python3 -B -m retrieval_replay demo repaired --export "$out/fixed.json"
PYTHONPATH=src python3 -B -m retrieval_replay repair "$out/change.json" "$out/fixed.json"
```

The first three checks each exit 1. Inspection shows `badge-v2` first among candidates and second in the final hits. The [plain checklist](../src/retrieval_replay/plain.py) flags the same loss. Both checkers use the same validated data. Retrieval Replay adds before and after IDs, ranks, gains and remaining misses. No speed or accuracy advantage has been established.

A missing ranking leaves the decision open and exits 2. Replaying the complete export restores the evidence and the original HOLD (1). The repaired example passes with 2/2 (0). For a verified repair, require both exit 0 and a first line starting with `REPAIR VERIFIED`. This checks the same plan, identical baseline and removal of the loss. The original capture stays untouched. In automation, check the verdict and exit together. A failed import can also exit 1.

A `REVIEW` note means a reported stage had more candidates than the output returned within the requested limit. Check filtering and truncation. An intentional filter can produce the same pattern. Missing stage data leaves the cause unknown.

## Further reading

- [Elastic’s reciprocal rank fusion reference](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion) gives the formula and rank-window choices for a live engine.
- [Haystack’s InMemoryBM25Retriever](https://docs.haystack.deepset.ai/docs/inmemorybm25retriever) describes the lexical component used by the optional example.

[Back to the CLI](../README.md)
