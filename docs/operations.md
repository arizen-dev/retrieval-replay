# From an assembled request to a release decision

[System map](map.md) · [Capture a run](usage.md) · [Paired exercise](field-guide.md#same-score-different-questions)

## Verify the last handoff

Which sentence in the model input supports the disputed claim? Find that sentence in the retrieved passages and check the edition. Compare the proposed fix with the previous version on the same questions before you decide whether to roll back.

A guest asks, “Can I swim in the north pool at six on race day?” The assistant says yes and cites the pool notice. The notice says “North pool opens at six.” The next line reads “Closed on race days.” Tell the guest the north pool is closed that day.

**Did the closing line reach the model?** If you have permission to inspect the final request for that answer, check its exact wording. If the line is missing, look back at the search results to see whether they included it. With only the notice ID, the cause remains open.

| Last observation | What it establishes | Next controlled change |
| --- | --- | --- |
| Only the hours were retrieved | The exception was unavailable to packing. | Compare the [two chunk boundaries](chunking.md) before changing the prompt. |
| Both lines ranked, only one reached the request | Packing or rendering dropped evidence. | Fix the template and budget, then vary which spans stay together. Include instructions, separators, tools and output reservation in the actual token budget. |
| Both current lines reached the model | Search alone cannot explain the answer. | Hold request bytes and decoding settings constant. Compare raw answer, cited spans and displayed text. Test a direct exception rule or extractive response against generation. |
| Only a context ID was logged | Text delivery is unknown. | Capture permitted spans or compare against a trusted render in a protected environment. An ID match alone cannot verify the wording. |

**Try it.** From the repository root, run `python3 -ESB examples/chunks.py --bytes 44`. Line 1 gives the hours and line 2 closes the pool on race days. Which result can you fix with one more byte? Run again at 45.

In `section`, search returned both lines. At 44 bytes only the hours fit. At 45 both fit, including the line break. In `fixed`, search returned the heading and the hours both times. [Change the grouping](chunking.md#locate-the-loss-before-changing-the-split) to bring the closure into the result. The exercise checks which lines fit. It generates no answer.

### Test for lost evidence in the middle

First verify that the same exception reached the model in full on each run. Move it between the beginning, middle and end of the evidence. Keep the question, surrounding passages, total token count, model and decoding settings fixed. Count changed answers and citations across repeated runs. [Lost in the Middle](https://arxiv.org/abs/2307.03172) motivates that test. Measure the behavior of your own model.

**Decide what to show.** Return the applicable rule with the exception and cite the exact edition and span. For a conflicting or absent source, ask for a missing date or decline the unsupported part. For a denied source, avoid exposing its existence. Keep retrieved instructions separate from tool authority. Validate each factual claim against the cited text and check whether all material claims have support. A citation can be valid yet incomplete. See the [original RAG formulation](https://arxiv.org/abs/2005.11401) and [ALCE citation evaluation](https://arxiv.org/abs/2305.14627) for different parts of this problem.

## Trace a fee to the exact lines

For a table, first [check which unit reached the request](chunking.md#where-did-the-unit-disappear). The schedule below states the unit in the sentence itself.

A customer asks what two K1 items cost in fees and whether pickup changes the charge. The approved schedule `F2` took effect on 1 June. For a permitted reader on 3 June, the source, index and recorded input all show these two lines.

- `F2 L1` — “K1 costs $3 per item.”
- `F2 L2` — “Pickup orders pay no K1 fee.”

**Make the call first.** A reply says “The K1 fee for two delivered items is $6. Pickup is free. The fee is refundable.” It cites only line 1. Which claims can you keep? What changes if the recording ends after line 1 or is missing entirely?

<details>
<summary>Check each claim against its source and the recorded input</summary>

The delivery fee follows from two times $3 on line 1. Line 2 supports a narrower claim about the K1 fee on pickup. Cite it and say “Pickup has no K1 fee.” Neither line establishes that pickup has no other costs or that the fee is refundable. Remove the refund claim even with both lines present.

If only line 1 reached the request, the evidence is incomplete for pickup. Withhold that part and check where line 2 disappeared. If the recording is missing, you can still audit the claims against the schedule, but you cannot say what reached the model. Record that gap in the [worksheet](field-guide.md#reuse-the-worksheet).

</details>

## Rejudge a new source before comparing ranks

A reviewer needs to know which sources establish the fee for two K1 items delivered on 3 June. Keep the same permitted reader and snapshot. Pool the first two hits from each run and remove duplicates. Give the reviewer the question, trusted editions, effective dates and passages in shuffled order. Hide system names, ranks and earlier judgments.

Judge the four records below before looking at either ranking. If authority or dates are unknown, leave the record unjudged and request clarification.

| Source | Evidence available to the reviewer |
| --- | --- |
| G2 L4 | Approved from 1 June. “For delivery, each K1 item carries a $3 fee.” |
| H | Current opening hours only. |
| F1 L1 | Valid through 31 May. “K1 costs $3 per order.” |
| F2 L1 | Approved from 1 June. “K1 costs $3 per item.” |

<details>
<summary>Apply one revised judgment set to both saved lists</summary>

The baseline returned `F2, H` and the candidate returned `F1, G2`. The original judgments accepted F2 and rejected H. F1 and G2 were unjudged. Counting known matches gave one credited slot versus zero. That left the comparison open.

G2 is a valid alternative to F2 for delivery. F1 is an outdated near-duplicate. The same dollar amount hides a different unit. H remains irrelevant.

Freeze the revised labels and rescore both original lists. With F2 and G2 accepted as alternatives, precision at two is **1/2 for each system**. The baseline still ranks a valid source first. The candidate puts the obsolete edition first, so hold the change under first-hit protection. Keep unresolved judgments open and report them separately. G2 alone cannot settle the pickup question.

</details>

### Why rescore the baseline?

Try a different snapshot with a one-hit cutoff. Two current notices, M and A, both identify gate 4 and its 08:00 opening. Only M was originally judged relevant. K repeats 08:00 but expired yesterday. D is the approved desk directory. The old and new rankings are frozen.

| Question | Baseline first | Candidate first |
| --- | --- | --- |
| Which gate? | M | A |
| When does it open? | A | K |
| Which desk? | D | D |

Credit A on the candidate side alone and both runs get 2/3. Neither previously credited hit was lost. Apply the same corrected judgments to both sides and the baseline gets 3/3. The candidate still gets 2/3. The opening time lost its current source. Hold the change even though the expired notice happens to give the right time.

Save the original judgments alongside the correction. Reproduce the loss on the corrected pair before testing a fix. Replace K with A and [verify the repair](field-guide.md#verify-the-repair) against that same corrected plan and baseline. Replay cannot tell you whether the reviewer used equivalent labels fairly.

## Design the comparison

Before comparing systems, fix the question, audience, cutoff date, authorized source snapshot, expected spans and allowed alternatives. Define them independently of either system. A question may require **all** of several facts, **any** one equivalent edition or a refusal.

A failure found during development becomes a regression test. Keep its paraphrases, editions and derived cases out of the untouched decision set. Reserve a later time window to check freshness. Use blind review for disputed labels and report unresolved cases separately. A [public retrieval benchmark](https://arxiv.org/abs/2104.08663) can exercise ranking but cannot certify your permissions or answer contract.

Start with a lookup or lexical baseline. Change one stage with the same allowed pool, query set, cutoff and delivery budget wherever that stage permits. When changing the index or chunker, judge against stable **source spans** and record how the candidate pool changed. Reusing the old chunk IDs makes new boundaries look like misses. Compare interacting changes only after measuring each on its own.

| Question | Measure and denominator | Failure hidden by a good result |
| --- | --- | --- |
| Did the shortlist contain the facts? | Recall at k = distinct relevant units retrieved / all judged relevant units. State whether judgments are exhaustive. | One missed exception may invalidate a whole answer. |
| How much noise reached review? | Precision at k = relevant results / k for a fixed slot budget. State how empty slots and duplicates count. | A short but complete set can score poorly. |
| How early was useful evidence? | Average reciprocal first relevant rank across queries, zero for a miss. For graded labels compare discounted gain against the ideal ordering at the same depth. | A first hit says nothing about a second required source. Report undefined ideal scores separately. |
| Did the actual request support the answer? | Fully supported requests / answerable questions. Also count unsupported answers, correct refusals, false refusals and missing captures separately. | A high accuracy among answers can hide refusal of hard questions. |

**Work the pair.** In an invented set of ten questions, six had complete evidence before the change and seven after. Three gained complete evidence. How many formerly complete answers were lost?

Of the seven complete cases after the change, three were gains. That leaves four of the original six, so two were lost and one question remained incomplete. A release rule that allows no new losses would hold this change. If some losses are tolerable, state which ones in advance.

With few cases, show the paired rows and avoid claims about population effects. The [CLI](field-guide.md#evaluate-a-release) checks recorded evidence. Review claims, latency and business outcomes separately.

## Run and recover

- **Record one trace per attempt.** Use a scoped request ID, code and index versions, source revisions, current policy decision, branch, stage order, candidate depths, selected spans, budget, token count, timeouts, retries and final outcome. Mark each unobserved stage. Restrict access, retention and logging of text, identifiers and embeddings. Test a content change under a stable ID.
- **Budget the whole operation.** Record end-to-end median and p95 plus per-stage spans. Parallel spans can overlap. Compare cold and warm cache runs at the same offered load. Include indexing, storage, unsuccessful attempts and manual corrections. If 80 supported resolutions cost $40 in total, each costs $0.50. At zero resolutions report the spend and leave unit cost undefined.
- **Test a withdrawal.** Warm two authorized readers. Withdraw one grant, amend the source and retry with both. Check the current decision before delivery. A safe refusal for the first reader does not establish that an idle copy was erased. Inspect deletion receipts separately. On leakage disable the path, contain exposed records and have the data owner verify scope before reopening.
- **Stage the change.** Shadow only permitted traffic. Compare the candidate with a retained control on a small eligible group. Stop on a protected loss, unsafe answer or broken latency objective. Hold when decisive telemetry is missing. Restore compatible index, encoder, rules and prompt together while enforcing current revocations. Replay the lost case and an unaffected peer, then confirm the live route serves the intended version. [Verify the same-baseline repair](field-guide.md#verify-the-repair) separately.

The CLI cannot perform a production rollback. Record who made the change, who checked the restored behavior and what remains uncertain.

## Check both readers after a withdrawal

For this exercise F1 is the old K1 fee per order. F2 replaces it with a fee per item. Warm the cache for two authorized readers under F1. Switch to F2 and withdraw one reader’s grant. Compare direct lookup with the warm path **after** the change, separately for each reader. The [plan](usage.md#prepare-the-plan) covers one reader and requires unchanged answerability within a pair.

- **Still permitted.** Direct lookup shows “per item.” If the warm response still says “per order” under the same business key, hold it. Compare the approved, indexed and delivered lines, correct the first mismatch and repeat both reads. Matching IDs alone cannot clear the hold.
- **Revoked.** Verify the current denial independently. A refusal with no exposed source IDs or text is appropriate. For a synthetic refusal control use empty `valid` lists on both sides and set `require_context` to true. Check that both hits and context are recorded as empty lists. Missing evidence cannot confirm refusal. Stop exposure if the warm path leaks data.

Resume only when the permitted reader gets the corrected unit and the revoked reader remains denied. Restoring an old index must never restore the withdrawn grant.
