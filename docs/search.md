# Which search method earns its cost?

[System map](map.md) · [Passage design](chunking.md) · [Reranking](cross-encoders.md)

The choice of search method depends on how people ask for information and which details the match must preserve. A search for “K1 fee” can match the code in “K1 charge per order.” A customer who asks “How much do I pay for each delivery?” gives you no code and uses different words. Even if search finds the same price list, one order can have several deliveries. Check the current, permitted rule and its unit before quoting a price.

**Lexical search** matches words or codes in the question with terms in passages. Each passage uses few of the terms in the full vocabulary, so its representation is called sparse.

**Dense search** represents questions and passages as lists of numbers called vectors, or embeddings. Nearby vectors can surface a paraphrase even when the words differ. They can also put a plausible but wrong code first.

**Hybrid search** combines the two result lists. To judge what each method contributes, keep the questions and permitted sources the same across methods.

For example, change “K1 fee” to “K2 fee” to test whether each method respects the code. Keep the delivery question as a separate test of whether the rule actually applies.

## Freeze the comparison

Choose one permitted snapshot, a reader, an effective date and a small set of judged questions. Include a literal code, a paraphrase, a negation, an exception and a no-access control. Record acceptable alternatives separately from facts that must appear together. Keep the original query alongside every rewrite. Derive tenant and access constraints from trusted identity and policy.

Use direct lookup for a known key. If the required record is missing there, inspect ingestion, version and authority. If it exists, compare the following routes on the same passages.

| Route | What to inspect | Cheapest discriminating test |
| --- | --- | --- |
| Sparse lexical | Terms and document frequencies in the index, field weights and query tokens | Try `K-1`, `K1` and a quoted phrase. If two distinct codes collapse, preserve a separate exact field. |
| Dense vector | Query and document embeddings, similarity function and nearest neighbors | Try the same fact as a paraphrase and with a changed number. Inspect exact vector scores before blaming the search index. |
| Hybrid | Ordered IDs from each route, their union and the fused cutoff | Remove one route at a time. Count unique recoveries lost and irrelevant candidates displaced. |
| Structured filter plus search | Eligibility rules and the permitted candidate count | Compare filtering before the limit with a controlled offline reference over eligible records. A short filtered list may hide eligible matches deeper down. |

**Sparse baseline.** When the query includes “K1”, repeating that term can help a passage rank. In a typical BM25 scoring rule, each extra mention contributes less than the first. This diminishing return is called saturation. BM25 also accounts for how many documents contain the term and how long each document is. Moving a title into every child can alter all three. Inspect analyzer output before changing weights. Test case folding, stemming, punctuation, stop words and units. A query for “without a receipt” should remain distinguishable from “with a receipt.” Keep a raw query control when trying synonyms.

**Dense baseline.** A bi-encoder encodes the question and passage independently, so the index can reuse each passage vector. To make one vector from many token vectors, a model might average them or use a designated token. This step is called pooling. Changing it can change which passages appear closest to the question. Pin model revision, query and document instructions, tokenizer and length limit, pooling, dimension, normalization and distance function. Equal dimensions alone do not establish compatibility. Re-embed affected documents on a representation change and switch the matching query configuration with the index. Keep a known pair to catch a swapped encoder or lost title.

For unit-length vectors, cosine and dot product induce the same order. Raw dot products also depend on vector length. Verify whether your engine returns distance or similarity before sorting. Never compare a BM25 score directly with a cosine score as if both expressed the same probability.

## Is approximation losing neighbors?

Approximate nearest-neighbor search (ANN) trades exactness for a smaller search workload. Isolate that trade before changing the embedding.

1. Choose a bounded permitted slice that fits an exact scan. Score every vector in that slice against each frozen query. Use the same metric, filter and deterministic tie rule as the comparison.
2. Run the approximate index over that same slice. Compare its first *k* IDs with the exact first *k*. Divide intersection size by the number of exact results available up to *k*. Report an empty reference separately.
3. If exact search finds the needed ID and ANN misses it, vary search effort before retraining. For a graph index, try a wider search frontier. For a partitioned index, probe more partitions. Track memory, build time and p95 latency. Repeat with restrictive filters and recent inserts.
4. If exact search also misses, inspect query representation, truncated passages and judgments. Higher search effort cannot improve the exact ordering.

**Two different recalls.** Exact results are A, B, C. ANN returns A, B, D. Neighbor recall at three is 2/3. If the only required fact is C, required-source recall for ANN is 0/1. If only B is required, it is 1/1. Measure both before paying for more exact neighbors.

## Recompute a fusion decision

Use reciprocal rank fusion (RRF) when the lists have complementary evidence and different score scales. Each occurrence of an ID contributes `1 / (60 + position)` in this example. Positions start at one. A missing ID contributes zero. Resolve ties by ID. The constant 60 controls how much relative weight early positions get. It is separate from the number of results to keep.

The exercise switches from prices to boat hire so you can follow the same results into the reranking exercise. From the source root, inspect the ranks in [compare.py](../examples/compare.py). The code computes fusion locally from invented orders. It runs neither BM25 nor an embedding model on the price questions.

**Predict before checking.** Dock ranks first in both lists. Lexical ranks permit second and weather third. Dense reverses those last two. What can a reranker recover if each route contributes only its first result?

```sh
python3 -ESB - <<'PY'
from runpy import run_path
example = run_path("examples/compare.py")
_, _, lexical, dense, _ = example["CASES"]["rank"]
fuse = example["rrf"]
for depth in (1, 2, 3):
    scores = fuse(lexical[:depth], dense[:depth])
    print(depth, [(doc, round(score, 6)) for doc, score in scores])
PY
```

<details>
<summary>Check the scores and the tie</summary>

| Depth per route | Dock | Permit | Weather |
| --- | ---: | ---: | ---: |
| 1 | 0.032787 | absent | absent |
| 2 | 0.032787 | 0.016129 | 0.016129 |
| 3 | 0.032787 | 0.032002 | 0.032002 |

At depth one, the permit cannot be rescued downstream. At three, both lower scores equal `1/62 + 1/63`. Permit wins the second slot by ID. A deterministic tie makes the run reproducible but supplies no relevance evidence. Test whether a harmless identifier change could flip the decision.

</details>

## Decide whether to combine routes

Compare lexical alone, dense alone and fusion. Record depth per input list, distinct IDs in the union, reranker capacity and final byte or token limit. Two lists of 50 can expose up to 100 candidates. Give a single-route comparator a comparable opportunity or disclose that difference. Count candidates read as well as elapsed time.

For each question, follow the required source from the combined results to the final ranking. If neither route found it, revisit [source boundaries](chunking.md) or query scope. If it appeared in the union but missed the shortlist, examine fusion depth, duplicate weighting and ties. If it reached the shortlist but fell below the final cutoff, [test a cross-encoder](cross-encoders.md).

Keep a single route when the second contributes no necessary evidence at the agreed cost. When a route times out, label the degraded run and record what was unavailable.

The [optional local BM25 exercise](usage.md#haystack-example) runs a lexical index. The vector and ANN comparisons above require your own index. [Elastic’s RRF reference](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion) describes rank windows and constants for an engine implementation.

## Migrate embeddings and indexes

**Design exercise.** A new encoder produces vectors of the old dimension. A query-only deployment appears healthy, but exact product lookups now succeed only on the lexical branch. A matching shape does not guarantee a shared representation.

1. Reproduce the failure on a frozen, permitted snapshot. Compare exact old-query/old-document and new-query/new-document pairs with the observed mixed pair. Inspect token limits, input prefixes, normalization, distance direction and the actual model revisions. If both matched pairs work, fix routing before tuning ANN.
2. Build the new index separately. Preserve a mapping from each chunk to its stable source revision and offsets. Check missing sources, duplicates, withdrawn editions and new writes since the build started. Reconcile updates to a known cutoff or pause the cutover. Give caches an index and policy version.
3. Compare exact search with the approximate index on the same permitted candidates. If approximation loses a required source, trade search effort against p95 latency and memory. If exact search fails too, inspect the representation and query first. Report build time, stored bytes, peak rebuild memory and the cost of serving both versions.
4. Switch one eligible cohort to the **matched pair**. Preserve the old pair for rollback only if it can honor current grants, deletions and effective dates. Check a literal code, paraphrase, rare exception and revoked reader before and after the switch. Restore the authorized pair on a protected loss, then verify the served version and reevaluate the failed question.

Compare [Dense Passage Retrieval](https://arxiv.org/abs/2004.04906) for separate query and passage encoders with [HNSW](https://arxiv.org/abs/1603.09320) for an approximate search structure. These address different failure points. The built-in synthetic orders train neither.
