# Which retrieval route can support the answer?

[System map](map.md) · [Search and ranking](search.md) · [Measure the result](operations.md)

The records you need depend on what the reader wants to know. To list every vehicle with motor M covered by a service bulletin today, a garage needs the inventory and the records that link vehicles to bulletins. To find out what to do before starting a repair, the mechanic needs the instructions in the signed bulletin.

The SQLite exercise follows the links between records. A high text score for the bulletin alone cannot tell you whether the vehicle list is complete.

## Follow the records first

Predict whether a list of bulletin IDs alone would reveal a change in coverage. Then run the [SQLite exercise](../examples/paths.py) from the source root.

```sh
python3 -ESB examples/paths.py
```

| Day | East garage paths | Bulletin IDs |
| --- | --- | --- |
| 7 | M → v1 → N | N |
| 8 | M → v1 → N and M → v2 → N | N |
| 10 | M → v2 → N | N |

The East garage sees bulletin N on all three days, but the vehicles it covers change twice. The second vehicle has motor M from day 7, and its notice takes effect a day later. The first vehicle’s motor assignment ends at the start of day 10.

Join on site **and** vehicle and require both records to be in force at the requested time. To check that the sites stay separate, repeat the lookup for West, where the same motor has a different vehicle and notice.

**Design.** The example trusts the site argument. A service must derive the permitted sites from the authenticated request, use parameterized values and restrict the database role. Verify the actual reader role against [PostgreSQL row security semantics](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) if using that engine. Retain the source revision, row keys, effective time and observation time for each hop. A late correction can change what was known at a past date.

For the instructions, fetch the exact permitted bulletin edition. Retrieve within it only if the answer needs a passage. Cite the applicable clause and qualification. If the amendment is missing, show the verified inventory portion separately where allowed and withhold the repair instruction. Never turn a failed lookup into an authoritative empty list.

## When traversal earns its cost

1. **Fixed path.** A join handles a known number of links. For a changing chain of superseded bulletins try a [recursive query](https://www.postgresql.org/docs/current/queries-with.html) before maintaining a second store. Stop cycles, preserve distinct valid routes and expose depth or fan-out truncation.
2. **Variable paths.** Consider a graph when analysts ask different questions over branching dependencies. Resolve source-qualified entity keys first. Keep aliases as candidates until verified. A near match from another site cannot establish identity. Attach type, direction, validity, permissions and source evidence to each edge. Expand only authorized edges, including at the first hop.
3. **Hybrid graph and document search.** Lexical or vector search can find a seed, traversal can recover connected facts, and a passage search can find the governing clause. Check seed accuracy, full permitted paths, correct endpoints and passage support separately. A broken seed and a missing edge need different repairs.
4. **Corpus-wide questions.** A request for recurring themes across incident reports is different from enumerating vehicles. [Microsoft’s graph-based summarization study](https://arxiv.org/abs/2404.16130) explores community summaries for global questions. Summaries need links back to current, permitted facts and refresh on withdrawal. Use a simple grouped report when the categories already exist.

**Counterexample.** Take the two paths on day 8. Replace one signed link with a similar name in an unsigned message. Keep both paths in the reference set until its owner changes it. A completeness check must flag the gap even if the remaining path ends at N. Then change N to a different bulletin on the same row ID. Compare endpoint values as well as row IDs. Keep SQL if it matches the path set with less maintenance. This lab runs the join only.

## If one lookup cannot finish the job

| Situation | Smallest useful experiment | What would stop it |
| --- | --- | --- |
| One dense vector misses a model suffix | Add an exact field first. For longer passages compare [ColBERT late interaction](https://arxiv.org/abs/2004.12832), which keeps token representations and matches each query token to document tokens. Hold candidate depth and source revisions fixed. | No gain on exact variants, new paraphrase misses, index bytes or query time beyond the agreed limit. Measure separately from a cross-encoder that scores each pair jointly. |
| A small child chunk cites a footnote without its scope | Expand to a bounded authorized parent span, then deduplicate overlapping siblings. Compare with [indexing the section directly](chunking.md). | The parent displaces a required exception or contains material outside the reader’s access. |
| A wiring diagram determines applicability | Retain page, region and edition. Compare extracted text and layout with a page-image retriever such as [ColPali](https://arxiv.org/abs/2407.01449). Verify the cited region against the source, including adjacent cells. | Image storage is disallowed or page hits improve without recovering the decisive labels. Offer a manual page review. |
| The first document names a second bulletin | Resolve the explicit identifier once. For an ambiguous reference, write down the missing fact before allowing a second query. Charge every retry to one operation. | Denial, repeated evidence, exhausted time or unresolved conflict. Compare complete support and total calls with one query. |
| Two offices own separate indexes | If copying is permitted, compare a single synchronized index with parallel scoped queries. Keep each store’s status, edition and namespaced IDs through fusion. | A required store times out, denies access or has an incompatible snapshot. Mark the result partial where permitted. Do not retry under a broader identity. |

Before adding a router, label which questions actually need the expensive branch. Compare a fixed route, a deterministic rule and the proposed router on the same held-out requests. Include misroutes, fallback latency and the fraction of cases where the extra branch changed a supported answer. Retire a route that only changes internal scores.

[Return to the worked release check](field-guide.md#evaluate-a-release)
