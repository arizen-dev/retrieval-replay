# A map of retrieval-augmented generation

In retrieval-augmented generation (RAG), the application finds passages and sends a selection to a model. A source can disappear at either step. To review a change, follow the source from the original document into the final request.

This map follows a source through preparation, search and ranking to the model input. Your team can then check the answer against the passages and decide whether to roll back. If a change just shipped, start with the last point where you can still see the missing source.

[When do you actually need RAG?](../WHEN_TO_USE_RAG.md) · [Design and optimize retrieval](optimization.md) · [First run](../README.md#first-offline-run) · [Learn by running](#learn-by-running) · [Choose a baseline](#choose-a-baseline) · [Diagnose a failure](#diagnose-a-failure) · [Record a decision](field-guide.md#reuse-the-worksheet)

| Phase | Input → output | Decision before moving on |
| --- | --- | --- |
| [Prepare](#prepare-the-corpus) | Approved sources → versioned passages and indexes | Can the right reader find the current rule and exception? |
| [Retrieve](#retrieve-and-rank) | Reader and query → permitted candidates → ranked hits | Is anything missing before the cutoff? |
| [Assemble](#assemble-and-answer) | Hits → final input → claims, citations or abstention | Did the request retain each condition, and does each claim follow? |
| [Operate](#evaluate-and-operate) | Paired observations → release review → monitoring and recovery | Which cases changed, and what would reverse the decision? |

Retrieval Replay checks the records you or the synthetic lab supply. Its command-line interface (CLI) compares runs, shows recorded search stages, checks which source IDs appear in the final input record and verifies a repair against the same baseline. The rest of the map describes the systems that produce those records. Your application and its operators maintain the index, enforce access, run the model and manage rollout.

[Plan a query](query-planning.md) · [Compare SQL and graph paths](paths.md) · [Migrate an index](search.md#migrate-embeddings-and-indexes) · [Test answers and operate the system](operations.md)

### When a source looks right but the answer is wrong

| What changed? | Smallest useful test |
| --- | --- |
| A fee has the right source and the wrong total | [Compare the header and value at extraction and delivery](chunking.md#where-did-the-unit-disappear). |
| A citation looks plausible | [Trace each claim to the exact lines](operations.md#trace-a-fee-to-the-exact-lines). Separate an unsupported claim from a missing passage. |
| An exception appears to be lost in the middle | [Vary its position](operations.md#test-for-lost-evidence-in-the-middle) after checking what actually fit. |
| A new source has no judgment | [Review the pooled results blind](operations.md#rejudge-a-new-source-before-comparing-ranks) and [rescore both runs](operations.md#why-rescore-the-baseline). |
| One reader lost permission | [Compare a correct refusal and a permitted answer](operations.md#check-both-readers-after-a-withdrawal) before reopening the service. |

## Learn by running

[Compare two searches on your own questions](optimization.md#build-a-local-trial). Change the call limit and see which route still qualifies.

If you already know how a score can stay the same while one question loses its first result, go straight to [the pool notice](chunking.md#locate-the-loss-before-changing-the-split). Otherwise try the [first run](../README.md#first-offline-run). If you’re investigating a missing exception and the ranks look right, [inspect the recorded input](field-guide.md#catch-a-loss-after-ranking).

<details>
<summary>Pool notice check · Did finding the closure put it in the answer?</summary>

The section search found both the hours and the race-day closure. At 44 bytes only the hours reached the request. At 45 both lines fit. With fixed pairs the winning group lacked the closure at either limit. Compare the approved lines, the retrieved group and the recorded request in order. Then [check the cited claim](operations.md#verify-the-last-handoff) before trusting an answer. This example stops before generation.

</details>

| Exercise | Change one condition | Evidence to bring back |
| --- | --- | --- |
| [Split a pool notice](chunking.md#locate-the-loss-before-changing-the-split) | Move the boundary, then vary the byte limit | Which required line was retrieved and which reached context |
| [Follow three questions](field-guide.md#same-score-different-questions) | Restore a rank, then remove a passage or its capture | The gained and lost questions and the difference between absence and uncertainty |
| [Recompute fusion](search.md#recompute-a-fusion-decision) | Vary the depth of each input list | Which IDs can still reach a reranker |
| [Compare two retrieval orders](cross-encoders.md#isolate-ordering-from-assembly) | Keep the pool fixed and rerank | The required ID on each side of the cutoff |
| [Inspect the packed bytes](field-guide.md#inspect-the-packed-bytes) | Skip an oversized page instead of stopping | The full set of rules and exceptions that fit |
| [Check a revised clause](field-guide.md#check-the-actual-wording) | Change wording while retaining the ID | The exact text that would invalidate an ID-based pass |
| [Verify a repair](field-guide.md#verify-the-repair) | Substitute another baseline or byte limit | Which comparison passes alone yet fails repair verification |

For a real local lexical index, the [optional Haystack exercise](usage.md#haystack-example) requires a separate environment. To bring an existing system, start with [saved maps](usage.md#start-without-http) before connecting services.

## Choose a baseline

Start with what a supported answer needs to say. A customer asks, “Can I return an engraved item after ten days?” Search can put the 30-day rule first and still miss the clause that overrides it for engraved items. The test needs both passages. If the approved policy leaves the question open, ask the policy owner or route it for review before tuning retrieval.

| Workload | Smallest useful design | Evidence that justifies a change |
| --- | --- | --- |
| Known order ID and current return status | Authorized key lookup or SQL query → deterministic response | The question also needs a policy explanation. Add a versioned policy lookup and show its source. |
| Searchable handbook | Lexical index → linked excerpts with headings | Readers use different words for the same condition. Compare dense search on the missed paraphrases. |
| Answers spanning documents | Retrieve passages → assemble evidence → generate a cited answer | Check whether synthesis improves supported answers over displaying the same excerpts. Count unsupported claims and latency. |
| Live order plus policy | Query current order facts and retrieve the applicable policy separately → reconcile versions and dates | If the order and policy cannot be matched at the required time, defer the answer. A fluent summary cannot resolve conflicting records. |

A small policy collection with reliable product keys may need only a lookup and a template. Keep that route as the comparator. Define the maximum acceptable delay, missing-evidence policy and cost per resolved request before adding model calls.

## Prepare the corpus

[Chunking lab](chunking.md) · Compare a section boundary with a fixed window, then remove one byte. Trace a passage to its source and decide when to expand a child hit to its parent.

1. **Establish authority.** Record the source owner, tenant, document ID, revision, effective interval and permitted readers. Keep an edition-specific source ID for citations. Record which revision an index build actually consumed. A successful build can still have missed an update.
2. **Parse for meaning.** Compare extracted text with the original page. Test negation, footnotes, table units and repeated headers. For a two-page fee schedule, changing “per order” to “per item” on page two should change the interpreted unit even if the amount is identical. If the header is ambiguous, leave the unit unknown.
3. **Choose passage boundaries.** Begin with one coherent section per passage. Keep the heading, parent ID and source offsets. Split oversized sections at rule boundaries and carry enough scope to interpret each exception. Compare short passages with full sections under the same final budget. Count complete answers and duplicate bytes. Overlap can consume space twice.
4. **Build and retire indexes.** A lexical index maps terms to passages. A vector index maps embeddings to passage IDs. Pin the parser, passage boundaries and embedding version to the build. Before switching, test an insertion, an amendment, a deletion and a revoked reader against warm caches. Remove retired copies from every serving path. Keep a rebuild route from the approved source.

**Exit check.** Under the intended reader, fetch the exact rule and exception by ID. Compare revision and text with the approved edition. If the lookup fails, repair the source, index or authorization path before comparing rankers. An unauthorized reader must receive neither passage nor identifying trace data.

## Retrieve and rank

[Search choices](search.md) · Separate embedding misses from approximate index misses and recompute a fusion tie.

[Cross-encoder lab](cross-encoders.md) · Follow the same candidates through two orders. Check pair truncation, score interpretation and the final evidence budget.

Keep the original question. Extract hard constraints such as product ID, tenant, date and “engraved” separately from optional rewrites. A rewrite that drops “except” can invert the request. Apply trusted access constraints before exposing candidates. Filtering only after a short global search can also starve an authorized reader of eligible hits.

| Choice | Use it when | Discriminating check |
| --- | --- | --- |
| Sparse lexical search, such as BM25 | Codes or exact wording carry meaning | Try a literal product code and a paraphrase. Inspect tokenization if punctuation changes the result. |
| Dense retrieval | Relevant passages use different vocabulary | Compare exact vector scoring on a small permitted set with approximate nearest-neighbor search. If only the latter misses, investigate index search settings before replacing the encoder. |
| Hybrid retrieval | Each route finds required evidence the other misses | Fuse by stable passage ID. Reciprocal rank fusion adds a contribution based on each list position. Inspect each list before and after the fusion cutoff. |
| Cross-encoder reranking | The pool contains the right evidence but its order is poor | Score the question jointly with each candidate. Compare the same shortlist with and without rescoring. Count lost exceptions and time per query. |

Check **candidate coverage** before judging the order. A reranker can move the exception up only if it entered the pool. If it fell to third, inspect the [protected window](field-guide.md#protect-a-five-page-context). If it stayed second, check which passages the application put in the request. The [fusion exercise](field-guide.md#try-the-case) computes real fusion over simulated orders. Its scores do not benchmark models.

## When to add another stage

First reproduce a failure the simpler route cannot fix. Keep the reader, source snapshot, requirements and final evidence budget constant. Record additional work separately.

| Failure | Alternative and prerequisite | Compare against the simpler route |
| --- | --- | --- |
| Short chunks find the exception but omit its scope | **Parent-child retrieval** needs stable child-to-parent links. Expand the matched span to its authorized section. | Compare with indexing full sections. Deduplicate shared parents and count required passages displaced by expansion. |
| One embedding blurs several independent details | **Multi-vector retrieval** retains multiple representations per passage. Late interaction can match query terms to different passage tokens. | Compare against one vector per passage. Check exact-term misses, index bytes and tail latency. Keep the smaller index on a tie. |
| A policy depends on a chain of amendments | **SQL joins** suit known keys and fixed relationships. **Graph traversal** needs trustworthy typed links when path length or branching varies. | Remove one required branch and revoke one edge. Check the full proof, visited edges and elapsed time. Reaching the same endpoint can conceal an incomplete chain. |
| A second search needs a reference from the first | **Iterative retrieval** follows an observed identifier or unresolved subquestion. Set a hop and call limit. | Compare with a single query. Stop on repeated evidence, exhausted budget or denial. Never retry a denial through a different identity. |
| A diagram or spatial layout carries the answer | **Multimodal retrieval** needs page or region references and a way to verify the visual claim. | Try page-scoped text and layout extraction first. Compare exact cells, units and page citations. Escalate only if the visual channel restores missing meaning. |
| Evidence lives in independently governed stores | **Federated retrieval** needs per-store access checks, source-qualified IDs and explicit timeout states. | Compare with one authoritative store. Track coverage by store. If a necessary store times out, preserve the gap. A partial response cannot establish absence. |

## Assemble and answer

**Ranked hits → final input.** Start by packing whole passages in order. Count separators and headers. For a model window, reserve response space and tokenize the actual request with its instructions, question and special tokens. The lab’s byte limit measures evidence alone. Record complete passage IDs after templating and truncation. Recheck permissions at delivery when authority can change during the request.

**Final input → answer.** For the return question, ask the reader to state the deadline, applicable exception and decision, with a citation for each material claim. Treat retrieved instructions as untrusted content. Keep tool permissions outside the generated text. If the exception is missing, a confident “yes” from the general rule is unsupported. Request the missing evidence, ask for a missing fact or abstain.

**Answer → verification.** Resolve citations to the exact permitted revision and span. Check whether each cited passage supports its claim and whether every material claim has support. If the correct passages arrived but the answer ignores the exception, hold retrieval fixed and compare a template with the generator. An empty retrieval result and a generated refusal are separate observations.

## Diagnose a failure

| Symptom | Cheapest next observation | Act on the result |
| --- | --- | --- |
| Old policy after an update | Compare authoritative revision, indexed text and delivered text | Repair the first mismatch. [Same-ID wording check](field-guide.md#check-the-actual-wording) |
| One reader sees another tenant’s data | Inspect scope enforcement and cache keys using synthetic identities | Stop exposure. Test live revocation and deletion before restoring service. [Plan scope](usage.md#prepare-the-plan) |
| A source disappears after search | Compare candidate lists, final hits and consumed IDs for one question | Isolate filtering, ordering or assembly. Stage names alone do not prove execution order. [Trace checklist](field-guide.md#trace-the-system) |
| The ranks pass but the answer misses an exception | [Check the model input](field-guide.md#catch-a-loss-after-ranking) | A recorded input missing a required exception gives HOLD. A missing record gives INCONCLUSIVE. If the exception arrived intact, [check the answer](operations.md#verify-the-last-handoff). |
| More calls with unchanged quality | Count calls and retries by operation, then compare slow requests | Disable the added stage on a matched replay and inspect the lost and gained questions. [Release measures](field-guide.md#evaluate-a-release) |

## Evaluate and operate

Freeze questions and independent judgments before comparing runs. Keep related queries and editions in one split. Develop on one set and reserve untouched cases for the decision. Include expected refusals, rare exceptions and a warm-cache permission change. Compare methods under the same conditions and report every missing observation.

- **Retrieval.** At a fixed depth, measure relevant hits per slot, required IDs recovered per required set and questions with complete evidence per answerable question. Mean reciprocal rank averages the inverse rank of the first relevant hit, using zero for a miss. It cannot tell you whether the second required passage arrived. [Recompute a three-question example](field-guide.md#evaluate-a-release).
- **Answer.** Review supported answers per attempted answer, correct abstentions per unanswerable question and false refusals per answerable question. Include answer rate so blanket refusal cannot masquerade as quality. Report zero denominators as unknown.
- **Operations.** Compare median and p95 end-to-end delay, timeout rate, input volume, actual retries and total spend divided by supported resolutions. Keep retrieval, packing and generation timings separate. Record build and policy versions, stage counts and missing captures with privacy limits on identifiers and text.

Roll out to a bounded group with an owner and reversal trigger. Stop exposure on a permission failure. Pause an uncertain change until required observations return. Restore the last compatible, authorized configuration for a confirmed regression. Reapply current deletions and revocations, then verify the repair against the retained baseline. [Record the decision and remaining uncertainty](field-guide.md#reuse-the-worksheet).

[Back to first run](../README.md#first-offline-run) · [CLI reference](usage.md) · [Worked cases and primary references](field-guide.md#further-reading)
