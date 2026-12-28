# When should a search issue another query?

[System map](map.md#retrieve-and-rank) · [Search and fusion](search.md) · [Structured paths](paths.md)

Start with one direct lookup. A second query makes sense when you can name the unresolved fact, the permitted source that could resolve it and the condition for stopping. Before spending another call, check that the first search asked the right question.

A garage wants to know which vehicles using motor M were covered by a service bulletin **on day 7**. The search service defaults to day 8. A rewrite keeps “motor M” and “service bulletin” but drops the date. How would you check whether the result still answers the garage’s question?

## Decision drill

The [fleet example](../examples/paths.py) contains dated installation and bulletin records. Use East for both requests. The first asks about day 7. The unchanged control asks about day 8. A valid answer must enumerate the full set of applicable motor, vehicle and bulletin triples for the requested day.

**Decide before checking.** If the two routes return the same bulletin IDs, what evidence would convince you to keep the rewrite? Which field could you validate before spending a search call?

Run from the source root with Python 3.12. This invokes the existing SQLite lookup. The assignment of a default date simulates the rewrite error. No planner or model runs.

```sh
python3 -ESB - <<'PY'
from runpy import run_path
paths = run_path("examples/paths.py")["paths"]
for requested, rewritten in [(7, None), (8, 8)]:
    effective = 8 if rewritten is None else rewritten
    plain = set(paths("east", requested))
    candidate = set(paths("east", effective))
    print("requested", requested, "searched", effective)
    print("plain", sorted(plain), "candidate", sorted(candidate))
    print("extra", sorted(candidate - plain), "missing", sorted(plain - candidate))
PY
```

<details>
<summary>Compare the paths and make the call</summary>

| Request | Plain lookup | Candidate | Decision |
| --- | --- | --- | --- |
| Day 7 | M → v1 → N | M → v1 → N and M → v2 → N | Hold. The second vehicle is premature. |
| Day 8 | Both paths | Both paths | Control unchanged. |

Vehicle v2 already has the motor on day 7, but its notice starts on day 8. Both routes return the same distinct bulletin set {N} for both questions. The paths agree on just one request out of two (1/2).

Across the two requests the candidate includes all three required path occurrences and one extra. Recall is 3/3 and precision is 3/4. Checking only for missing sources would overlook the extra assertion.

Reject the changed date before dispatch. Bind the original day to both parts of the join, then rerun the two requests. Setting `effective = requested` is a known-answer control for the routing error. Both differences should be empty. It does not demonstrate that a planner can infer a missing date from ambiguous prose.

</details>

## Keep constraints outside the rewrite

Record the original question and the resolved fields separately. In this example the **site** comes from trusted access scope, the **motor** identifies the subject and the **day** determines applicability. Preserve operators such as “before” versus “on”, explicit exclusions and units. Resolve relative dates once with a known clock and time zone. If the date is genuinely ambiguous, ask for clarification before issuing a historical query.

Allow the planner to change search wording within those limits. Compare every proposed tool call with the original constraints. Bind identifiers and time as query parameters. Check that results carry the intended site, revision and effective interval. The local example trusts its site argument. Your application must enforce authority independently on every branch.

## Choose a plan for the missing fact

The plans below differ in what prompts another lookup. For this comparison, count one call each time the application asks a retriever or store for information. A single SQL statement joining two tables counts as one call. The examples cover one operation each. The next section includes model calls in the overall budget.

| Plan | What it does here | Cost and stopping rule |
| --- | --- | --- |
| Plain | Bind East, M and the requested day to the [dated join](paths.md#follow-the-records-first). | 1 lookup. Stop when the authoritative result is complete. Keep this route for the two fleet questions. |
| Multi-query | For an instruction search, try “service bulletin” and “maintenance notice” within the same site, date and edition. [Fuse](search.md#recompute-a-fusion-decision) by scoped ID. | 2 searches. Compare with the original wording alone. Drop a variant that adds no required passage. More synonyms cannot repair a missing date. |
| Decomposition | When records live apart, retrieve the applicable vehicles, then issue one batched notice lookup for those keys at the same effective time. | 2 calls if batching is available. If a necessary store is unavailable, mark the chain incomplete. Avoid a call per vehicle when a join suffices. |
| Adaptive | Route exact coverage questions to the join. Fetch an instruction passage only if the question also asks what the mechanic should do. | 1 or 2 calls. Compare with always doing both. Count missed instruction requests as routing failures. |
| Corrective | Check the returned evidence against the request. If the response used the wrong day, discard it and retry the authorized join once with the original date. | At most 2 lookups. Stop if the mismatch repeats or the source cannot establish validity. Prefer a pre-dispatch check when the bad argument is already visible. |
| Bounded agentic | For an unfamiliar chain, let a planner choose among permitted lookups using an observed reference, such as a bulletin pointing to an amendment. | Limit actions across the whole operation. Stop on complete support, a repeated reference, denial or exhaustion. Keep the fixed join for known paths. |

If the same fact goes by several names, multi-query search tries different wording. If the answer needs several facts, decomposition assigns them to separate queries. The timing of the decision also matters. Adaptive routing chooses a path before doing optional work, while corrective retrieval responds to a gap in the evidence already returned. When a planner picks its next tool dynamically, check each choice independently.

## Budget the entire operation

Suppose the application permits **three outbound calls total**, including planner invocations, retries and parallel branches. A local deterministic rule and an in-process comparison cost zero outbound calls. This illustrative limit covers planning and retrieval only. Reserve generation time separately. Enforce an elapsed-time deadline as well.

- A fixed remote join uses one call. A remote planning model followed by that join uses two. One call remains for a permitted amendment lookup.
- A remote planner followed by two parallel searches spends all three. No additional model judgment or fallback fits. Parallel execution can reduce elapsed time. Both searches still count.
- Charge a dispatched request even if it times out. Reserve capacity before fan-out. A retry or replacement worker inherits the remaining allowance. If the planner needs another turn, count it before starting it.

A denial ends the affected route immediately. Never retry under a broader identity or substitute an unapproved store. If required evidence is denied, withhold the dependent claim. A timeout leaves the evidence unknown. A successful empty response establishes absence only for the scope the source can authoritatively cover. If the next call repeats the same source, constraints and evidence without resolving a gap, stop.

## What would justify another stage?

Keep a per-request record of the requested and applied constraints, authorized route, reason for each extra call, observed source versions, final support and stop reason. Use privacy-safe identifiers. Compare exact answer sets for enumeration questions and complete supporting passages for explanatory questions. Track false inclusions, missed requirements, denial handling, calls per request and p95 elapsed time on the same held-out requests.

Require a recovered case that survives the unchanged control without broadening access or exceeding budget. Roll back to the simpler route if a gain comes from silently changing the question. Use the [decision worksheet](field-guide.md#reuse-the-worksheet) to record the reversal condition. Replay can compare captured IDs, but it cannot independently establish whether a date was honored or an inventory was complete.

## Research context

[IRCoT](https://arxiv.org/abs/2212.10509) studies interleaving retrieval and reasoning for multi-step questions. Use it to ask whether the next search genuinely needs an intermediate fact. In the garage drill both keys and the day are already known, so a direct join supplies the comparison.

[Adaptive-RAG](https://arxiv.org/abs/2403.14403) studies choosing a strategy from predicted question complexity. [Corrective RAG](https://arxiv.org/abs/2401.15884) uses an evaluation of retrieved documents to guide subsequent actions. One decision can happen before retrieval, the other needs retrieved evidence. The SQLite example tests a lost constraint. It runs neither research model.
