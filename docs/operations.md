# From an assembled request to a release decision

[System map](map.md) · [Capture a run](usage.md) · [Paired exercise](field-guide.md#same-score-different-questions)

## Verify the last handoff

When a model gives a wrong answer, trace the claim back through the model input to the retrieved passages. Then compare the proposed fix with the previous version on the same questions and decide when to roll back.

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

To test order sensitivity, move an unchanged exception to the beginning, middle and end of an otherwise identical legal input. Count changed answers and citations across repeated runs. [Lost in the Middle](https://arxiv.org/abs/2307.03172) motivates that test. Measure the behavior of your own model.

**Decide what to show.** Return the applicable rule with the exception and cite the exact edition and span. For a conflicting or absent source, ask for a missing date or decline the unsupported part. For a denied source, avoid exposing its existence. Keep retrieved instructions separate from tool authority. Validate each factual claim against the cited text and check whether all material claims have support. A citation can be valid yet incomplete. See the [original RAG formulation](https://arxiv.org/abs/2005.11401) and [ALCE citation evaluation](https://arxiv.org/abs/2305.14627) for different parts of this problem.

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
