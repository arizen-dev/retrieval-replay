# From a retrieval export to a decision

Join the two runs by question ID. A trace ID usually changes on every run, so give each question a stable, opaque ID before collecting results. Set the cutoff and the sources `allowed` for each reader on each side. See [prepare the plan](docs/usage.md#prepare-the-plan).

## Export contract

Run one command on two sanitized local files in the same format.

```sh
retrieval-replay diff before.jsonl after.jsonl --plan plan.json --format openai --export comparison.json
retrieval-replay replay comparison.json --plain
```

Replace `openai` with `langsmith` or `otlp` as appropriate. Omit the option for [native captures](README.md). Each UTF-8 line represents one question or one OTLP batch of retrievals. Use `--html NEW_FILE` instead of `--export` to render a standalone diff directly. It includes question and source IDs. Protect it like the input. If writing HTML fails, the CLI preserves a known HOLD (exit 1) and otherwise exits 2. Existing files stay untouched. Every plan ID must occur once per file. Each file is limited to 4 MiB. Use 1–100 questions per plan and 1–100 hits per question at most, as set by `k`. Observed empty lists are permitted. Longer lists fail validation rather than being cut to fit.

| Format | Question ID | Ordered source IDs |
| --- | --- | --- |
| `otlp` | `question_id` inside the JSON string in the span's `metadata` attribute | OpenInference `retrieval.documents.N.document.id` by numeric index from zero |
| `llamaindex` | `tags.question_id` | `nodes[].node.id_` in returned order |
| `langsmith` | `extra.metadata.question_id` | `outputs.documents[].id` in array order |
| `openai` | `metadata.question_id` | The single file search call's `results[].file_id` in array order |

Use distinct string source IDs within a list. IDs start with an ASCII letter, digit or underscore and may also contain `./:@+-` after that, up to 128 characters total. Preserve the same aliases in the plan. No filename matching, score sorting, duplicate removal or lookup by text occurs.

- **OTLP JSON over OpenInference.** Export retrieval spans only. Each resource, scope and span list must be nonempty. Every span enters validation, including the last span of a batch. Supply span attributes as `{"key":"openinference.span.kind","value":{"stringValue":"RETRIEVER"}}` and use the same string representation for metadata and IDs. Attribute order is immaterial. Each observed document index needs an ID, including an index seen only in a content attribute. Gaps, duplicate attributes, reported dropped attributes and error status fail. With no document attributes, ranks are unknown. Use native JSONL to represent an independently confirmed empty result.
- **LlamaIndex instrumentation.** Serialize each `RetrievalEndEvent` with `class_name` set to `RetrievalEndEvent` and a stable question ID in the event tags. Include the nested node IDs. Do not sort by score or join on event IDs. Missing or null nodes leave ranks unknown. An empty array records zero hits.
- **LangSmith retriever run.** Supply a single `run_type` of `retriever`, no error and either an omitted status or `success`. LangSmith 0.18.2 also serializes `status: null` on completed runs. For that form, include an ISO 8601 `end_time` with a `T` separator. The sole output field must be `documents`. Use a document's top-level ID. A run ID, nested metadata, serialized constructor or generic `output` wrapper cannot substitute.
- **OpenAI Responses.** Supply a completed `object` of `response` without error or incomplete details. The `output` array must include exactly one completed `file_search_call`. Message and reasoning entries may accompany it. Check that the capture included `file_search_call.results`. Citations cannot reconstruct ranks. Repeated chunks of the same file need a separate capture with distinct stable chunk IDs if chunk-level rank matters.

## Decision boundary

[The CLI](src/retrieval_replay/cli.py) validates the plan, then [the JSONL reader](src/retrieval_replay/evidence.py) checks size and duplicate keys. [Adapters](src/retrieval_replay/adapters.py) retain just question IDs and hits. Other provider metadata and text are ignored. These are narrow projections, not full provider schema validators. Mixed provider markers, competing native rank fields and ambiguous calls fail closed.

The reader joins by plan ID. Both checkers share validation and therefore share its blind spots. Missing OpenAI results or a null result list means unobserved. Explicit `[]` records zero hits. The adapters never infer final context or intermediate stages. A plan requiring context needs a separate native capture of what reached the request.

The [decision](src/retrieval_replay/checks.py) returns PASS (0), HOLD (1) or INCONCLUSIVE (2). In otherwise valid records a forbidden hit takes precedence over missing ranks or context. Malformed files can prevent comparison altogether. An export contains the normalized pair, plan text and report. [Repair](docs/usage.md) compares against the same normalized baseline and plan. Keep original provenance separately if you need to audit the recording itself.

Only local files are read by `diff`. No provider SDK, credentials or collector are required. Follow the [privacy guidance](SECURITY.md) before processing. IDs can appear on the console. Keep both captures and exports private.

## Retrieval signals

Native rows can name a higher-is-better `score_scale` such as `topic-match-v1` and provide `stages.final` as ordered `[id, score]` pairs matching every hit exactly. Use a new scale ID when the scoring model or its calibration changes. Compare only within the same identified scale. A candidate list, an unnamed scale or rank positions alone cannot establish final scores.

The detailed CLI and HTML show the maximum final score (`top_score`), the mean of the first one to three scores in returned order (`mean_top3`), and returned IDs over plan k (`slot_utilization`). Missing ranks leave usage unavailable. Empty ranks give zero occupied slots. An optional nonnegative `fallback_penalty` records the producer’s actual deduction, including an explicit zero. Omission means unavailable. These values never set a verdict or estimate a probability. The [annotated trace](LEARN.md#annotated-trace-when-two-full-slots-disagree) uses the same scores for agreement and conflict.

The component choices draw on [RAG-LCC’s evaluator](https://github.com/HarinezumIgel/RAG-LCC/blob/9d7875528c40fd8e6b57fad0424e3cd78606f456/src/Chat/ConfidenceEvaluator.py#L233-L267). Here the slots describe returned ranks. The separate approval and exclusive expiry checks are local exercise rules.

The [fixed garage exercise](examples/turns.py) opts in with `typed_evidence: "garage-fees-v1"` in its plan. Its `conflicting_passages` flag records whether selected editions disagree on the same site and topic. False can still accompany scope drift. Missing or null means unavailable. Other values besides JSON booleans and null are invalid. Both detailed and plain comparisons recheck candidate context IDs against the edition table. A stale flag cannot clear a known violation. Missing or inconsistent flags on otherwise clean selections leave the typed result inconclusive.

For this plan, `diff` combines rank and required context protection with the typed check. Either HOLD gives exit 1. Otherwise an incomplete check gives exit 2 and two passes give exit 0. Plans without `typed_evidence` keep their original checks. A flag alone never enables the edition lookup. Use the [turn replay](TRACE.md) to check the original turn order and claims. No text inference runs.
