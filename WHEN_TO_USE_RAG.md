# When do you actually need RAG?

A customer asks, “Has my refund cleared?” If you have the order number and permission to read the payments ledger, look up the latest status and show it. Searching the refund policy could give you a convincing explanation of the rules without telling you whether anyone sent the money.

Now the customer asks, “Why was this item excluded?” If the order links to the exact policy and exception, open those records. If the applicable terms are scattered across more text than you can supply at once, try search. If the customer needs an explanation that combines the passages, you have a reason to test **retrieval-augmented generation (RAG)**. Compare that explanation with simply showing the excerpts.

## Try the same questions four ways

Suppose you support a team importing search results into Replay. You have five permitted paragraphs from the [import guide](docs/usage.md#compare-jsonl-captures) and the [scoring rules](ARCHITECTURE.md#retrieval-signals). Together they occupy 1,914 bytes. Each request can carry 800 bytes of evidence and use up to two reads.

| Request | What the caller has | What would settle it |
| --- | --- | --- |
| What fields does each file row need? | The `jsonl` record key and the term “file” | The format rule |
| Does empty `hits` mean we missed a measurement? | The term “hits” | The distinction between an empty result and an unobserved one |
| How do I record final scores, and when must I change the scale ID? | The phrase “named scale” | The recording rule and the linked calibration rule |

Which requests can you cover with a single read? From the repository root or extracted source archive, use Python 3.12 with SQLite FTS5. The [example](examples/routes.py) runs offline without an install.

```sh
python3 -IB examples/routes.py
```

<details>
<summary>Compare the four routes at 800 bytes</summary>

| Route | Requests with all required passages | Total calls |
| --- | ---: | ---: |
| Look up a supplied key | 1/3 | 1 |
| Send the whole permitted set | 0/3 | 3 |
| Take the first ranked passage | 2/3 | 3 |
| Search and follow one recognized link if present | 3/3 | 4 |

**Format.** Look up `jsonl`. Its 408 bytes tell you that each row needs `id` and `hits`. Search finds the same record. The key already solves the problem.

**Empty results.** Search for “hits”. Both the format and the interpretation mention the field. The first ranked paragraph gives the distinction in 363 bytes. An empty list records an observed empty result. A null value means the ranking was unobserved.

**Scores.** The top result says to supply a scale and scores in hit order. It takes 296 bytes and covers one of the two requirements. A text editor can find “named scale” inside “unnamed scale” in the linked paragraph. FTS5 treats “unnamed” and “named” as different words, so asking for more hits for the same phrase cannot recover that rule. The second read follows the known reference. Now the 668-byte packet also says to change the scale ID when the scoring model or its calibration changes.

</details>

## Change one constraint

```sh
python3 -IB examples/routes.py --bytes 1914
python3 -IB examples/routes.py --bytes 1913
python3 -IB examples/routes.py --calls 1
python3 -IB examples/routes.py --bytes 1914 --without-scale
```

- **1,914 bytes.** Keep the key for the first question. For the other two, one read of the permitted set suffices. You can skip the index if sending the extra text is acceptable.
- **1,913 bytes.** The whole packet exceeds the limit. Use ranked search for the second question and follow the link for the third. The two linked passages fit down to 668 bytes. At 667, abstain.
- **One call at the default 800 bytes.** The scale question stays incomplete. If it comes up often, try storing the two rules together and checking that their versions stay aligned.
- **Calibration excluded.** Even the larger budget leaves the scale question at best half supported. Get the missing rule from an authorized owner or leave that part unanswered.

### How to read the output

Each row starts fresh. A call means one local key lookup, bulk read or search. The key route skips a request with no key. Search uses SQLite FTS5 phrase matching with BM25 ranking and an ID tie-break. The follow-up can make one more lookup in the same permitted set, charged even on a miss. It cannot browse a URL. Loading the paragraphs and building the index are setup work.

`proposed_bytes` counts UTF-8 passage text plus one line feed between paragraphs. An oversized packet delivers nothing (`OVER`). `MISSING` means at least one required record is absent. `COMPLETE` counts required IDs in the simulated input. The final choices use those judgments **after** the run, preferring key, whole, rank, then follow. That order favors fewer moving parts. A team paying for every input token might prefer a smaller packet.

The requests and permissions are examples. No model runs here. The comparison measures evidence coverage and calls. It cannot establish answer accuracy, permission enforcement, latency or cost.

## Test the choice on your own work

Start with questions a person can check against current records. Mark which passages must appear together and which records the reader can see. Keep one question that should go unanswered. Run the simplest route first, then compare the evidence that actually reaches the request for each question. If the passages arrive intact but the answer is wrong, investigate how the answer uses them before adding another search.

In the [30-query comparison](TRADEOFFS.md#should-a-partial-match-trigger-another-search), a second search on selected questions raised correct destinations from 10 to 14 and calls from 30 to 54. It also lost two previously correct destinations. A team that must preserve those results should keep the simpler route.

[Choose a baseline](docs/map.md#choose-a-baseline) · [Check a recorded request](README.md#try-it-in-60-seconds)
