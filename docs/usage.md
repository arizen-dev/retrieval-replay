# Compare two local retrievers

[System map](map.md) · [First offline run](../README.md#first-offline-run) · [Diagnose a change](field-guide.md#try-the-case)

[Compare saved results](#start-without-http) on the same questions. A plan names the sources you accept. To check what reached the request, [record the selected sources](#verify-the-assembled-context) after the app assembles the request.

For offline comparisons, [sanitize local captures](../SECURITY.md). When testing a retrieval service, use synthetic data and trusted test endpoints. A service may log or forward what you send and charge for calls. Keep the exported JSON private. It contains questions, ranked and recorded context IDs, scores, stage names and the report.

## Install from source

On Linux, open a fresh shell in the source root with CPython 3.12 and uv 0.13.5. This version of uv includes the pinned build backend, so you can build and install the wheel offline in a new temporary directory. The CLI has no runtime dependencies. When you finish, discard the temporary directory to remove the build, cache and environment.

```sh
work=$(mktemp -d)
export UV_CACHE_DIR="$work/cache"
uv build --offline --no-python-downloads --wheel --out-dir "$work/dist"
uv venv --offline --no-python-downloads --python 3.12 "$work/env"
uv pip install --offline --no-deps --python "$work/env/bin/python" "$work"/dist/*.whl
"$work/env/bin/retrieval-replay" demo repaired
```

Expect `PASS` and 2/2. If the backend is missing, verify your uv version. The local distribution name is `retrieval-replay`. The command is `retrieval-replay`. Use `python -m retrieval_replay` to run the module.

## Prepare the plan

[examples/plan.json](../examples/plan.json) is a runnable two-question plan. A one-question equivalent for the badge check follows.

```json
{
  "k": 2,
  "allowed": {
    "before": ["badge-v1", "visitors"],
    "after": ["badge-v2", "visitors"]
  },
  "questions": [{
    "id": "badge",
    "text": "Where do I replace a badge?",
    "valid": {"before": ["badge-v1"], "after": ["badge-v2"]}
  }]
}
```

- Optional `context_budget_bytes` records a positive integer limit on evidence for both sides. A repair must use the same declaration. The caller counts bytes and enforces the limit. The CLI sees IDs and cannot measure the text or configure a service. See the [worked example](../examples/compare.py).
- `allowed` lists the sources a single test reader may see in each snapshot, including intermediate stages. Enforce access on the service before retrieval. Retrieval Replay detects a violation after it happens.
- With the default `"match": "any"`, `valid` lists interchangeable IDs. Use a distinct ID for each edition. Reusing an ID can hide a stale version. Two empty lists mean the question should receive no results. Changing answerability requires a separate test.
- Use `"match": "all"` on a question when every listed ID is necessary. Use the same nonempty set on both sides, small enough to fit inside `protect_k`. Losing even one previously present ID blocks the change, including a swap between two incomplete sets. For changing editions, use separate single-fact questions with side-specific alternatives.
- Supply 1–100 questions, each with a unique ID and 1–4096 printable characters of text. IDs and stage names match `[A-Za-z0-9_][A-Za-z0-9_./:@+-]{0,127}`. Lists of IDs cannot contain duplicates.
- `k` limits final hits to 1–100, default 5. The decision always checks whether a previously valid first result becomes invalid. Set `protect_k` (integer from 1 to `k`, default 1) to the application’s context depth. For alternatives, losing the last acceptable ID from this window also blocks the change. See [six observed hits and five consumed](../examples/window.json).

## Compare JSONL captures

Run `retrieval-replay diff before.jsonl after.jsonl --plan plan.json` in the directory containing your files. [Try a complete local comparison](../README.md#first-offline-run). Use `--plain` for the independent checklist or `--export NEW_FILE` for a replayable pair. Exports include the plan and question text.

Add `--signals` to see per-question slot use and score diagnostics on rank-only captures. Supplying `score_scale`, `fallback_penalty` or `conflicting_passages` on either side enables the same detail automatically. For [typed garage plans](../TRACE.md), the CLI shows both checks. A HOLD in either blocks the change, including with `--plain`, which uses the independent rank checklist. The `--html NEW_FILE` report includes signals even when the terminal output is compact.

[Final scores](../ARCHITECTURE.md#retrieval-signals) need a named scale and a matching `stages.final` list in hit order. Compare scores only within that scale. An unavailable score differs from a measured zero. A recorded fallback penalty, including zero, tells you nothing about a missing score.

Each file may contain up to 4 MiB. Write one UTF-8 JSON object per line, with exactly one row for every planned question in each file. Order can differ. The required fields are `id` and `hits`. Optional `context_ids` and `stages` follow the [response format](#capture-and-review). Omit passage text. Blank lines, duplicate fields or question IDs, extra fields and unexpected or missing questions are invalid.

Use `"hits": null` for an unobserved ranking and `"hits": []` for an observed empty result. Record `context_ids` only for questions with `require_context`. Missing required observations give INCONCLUSIVE unless another valid observation exposes an out-of-scope source, which gives HOLD. Use the same [replay and repair checks](#read-the-result) as for JSON pairs.

## Start without HTTP

Validate a plan and see its maximum request count before connecting. For an existing system, save each side as a JSON object mapping every question ID to its response. Use the response shape below. The two sides of [the handover example](../examples/handover.json) illustrate these maps. Run from the source root with the installed environment above.

```sh
"$work/env/bin/retrieval-replay" plan examples/plan.json
python3 - "$work" <<'PY'
import json, pathlib, sys
pair = json.loads(pathlib.Path("examples/handover.json").read_text())
for name in ("plan", "before", "after"):
    (pathlib.Path(sys.argv[1]) / (name + ".json")).write_text(json.dumps(pair[name]))
PY
"$work/env/bin/retrieval-replay" pair "$work/plan.json" "$work/before.json" "$work/after.json" --export "$work/recorded.json"
```

Use a fresh work directory. Stop if export fails or the new file is missing, even if an older capture exists elsewhere. Expect VALID (four possible requests, none sent) then HOLD (the permit left the window). `pair` accepts opaque results or observed stages. Rank order and scores come from your capture. The stage names are labels, with no guaranteed execution order. Retrieval Replay never invents missed telemetry.

## Haystack example

This optional example uses an existing isolated Python with `haystack-ai==2.21.0`. Set `HAYSTACK_PYTHON` to that interpreter. The CLI has no Haystack dependency. Each invocation builds two in-memory BM25 indexes on three fictional pages. The first run removes the permit from the second index. The repair restores it. No model or remote service is needed.

```sh
"$HAYSTACK_PYTHON" -B examples/haystack_pair.py > "$work/lost.json"
"$HAYSTACK_PYTHON" -B examples/haystack_pair.py --repaired > "$work/restored.json"
"$work/env/bin/retrieval-replay" diagnose "$work/lost.json"
"$work/env/bin/retrieval-replay" repair "$work/lost.json" "$work/restored.json"
```

Expect HOLD (1) then REPAIR VERIFIED and PASS (0). Revalidate if the package or corpus changes. The example controls the index change. The trace alone cannot prove why a document went missing.

## Verify the assembled context

A fee page can rank second and still disappear from the request if the first page takes up too much space. Even when the app takes results in order, a budget, filter or template can change which passages reach the final input.

For each question that needs a direct check, add `"require_context": true` to the plan and return `"context_ids": ["permit","fee"]` alongside `hits` on both sides. Record complete passages after the last selection step. Do not copy prompts or infer these IDs from ranks.

- IDs must be unique, permitted and drawn from the captured hits. Increase `k` if needed. A context list without the plan flag is a configuration error. Omit both fields for legacy ranking checks. A named score stage never substitutes for the list.
- A missing or null list alone leaves the comparison open (2). An empty list records an observed empty input. The new side must contain any one acceptable source or all required sources, according to `match`. A refusal requires an empty context. A violated context requirement blocks the change (1) even if the old input was also incomplete.
- Ranking and refusal checks still apply. The plan and original baseline, including context, must match for repair. The check relies on the capture. It cannot verify delivery to a model, passage contents, answer quality or current permissions.

Use the same Haystack interpreter as above. The example packs whole passages with headers into a character budget. It runs no generator.

```sh
"$HAYSTACK_PYTHON" -B examples/haystack_pair.py --context > "$work/short.json"
"$HAYSTACK_PYTHON" -B examples/haystack_pair.py --context --repaired > "$work/full.json"
"$work/env/bin/retrieval-replay" diagnose "$work/short.json"
"$work/env/bin/retrieval-replay" replay "$work/short.json" --plain
"$work/env/bin/retrieval-replay" repair "$work/short.json" "$work/full.json"
```

Both checks hold when the budget falls from 200 to 120 characters. The two BM25 hits keep their order and scores. The fee passage drops out. Restoring the budget verifies the repair (0).

## Capture and review

Keep the installation shell open. The next command requires two running test services on the specified ports with the IDs in **the two-question example**. It sends both questions to the baseline service first, then both to the new service. Each question takes one POST per service, for four requests in total. Both URLs must use literal `127.0.0.1`, an explicit port and `/query`. Retrieval Replay uses direct HTTP, ignores proxy settings and refuses redirects.

```sh
capture=$(mktemp -d "$work/capture.XXXXXX") &&
"$work/env/bin/retrieval-replay" compare examples/plan.json \
  --before http://127.0.0.1:8001/query --after http://127.0.0.1:8002/query \
  --export "$capture/pair.json"
```

Each request has JSON like `{"text":"Where do I replace a badge?","k":2,"trace":true}`. Services return HTTP 200 with a JSON object. The first hit ranks highest. Stage scores are finite numbers, shown in the order received. Retrieval Replay never sorts by score. Extra response fields are ignored.

```json
{"hits":["visitors","badge-v2"],"stages":{"candidates":[["badge-v2",0.9],["visitors",0.7]]}}
```

| Evidence available | What you can check |
| --- | --- |
| L0, final IDs with `stages` omitted or null | Loss of first place and changes to empty results |
| L1, named stage lists plus final IDs | Where a source appeared and how its position changed |
| L2, reproducible execution with verified source versions | Requires an external harness. This preview replays observations only. |

A nonempty `hits` array means results were returned. An empty array means a completed search with no hits, treated here as refusal. A null `hits` value means missing ranks. Missing the field entirely is invalid. The socket timeout is five seconds per blocking operation. Input files, individual responses and exports are each limited to 4 MiB.

If capture created the file, the following commands work with both services stopped.

```sh
"$work/env/bin/retrieval-replay" diagnose "$capture/pair.json"
"$work/env/bin/retrieval-replay" replay "$capture/pair.json"
"$work/env/bin/retrieval-replay" replay "$capture/pair.json" --plain
```

`diagnose` and `inspect` show the same detailed view. Look for the required ID in the stage lists and final hits. A stage difference suggests where to investigate. It cannot establish the cause. The last two commands recompute the decisions from identical observations.

The JSON file contains `plan`, `before` and `after`. Each side maps every question ID to a response object or null for a missing observation. The optional `report` is ignored on input. A new `--export` path saves a report with `exit` and `lines` alongside the normalized evidence. Compare rejects an existing destination before sending questions and never overwrites it. A later collision or write failure can still occur after requests. Replay only the file from the intended capture.

## Read the result

`report PAIR NEW_DIRECTORY` writes self-contained HTML, JSON (`vela.report.v1`) and CSV.

The coverage summary counts questions with complete ranked evidence. It shows the full number of planned answerable questions per side. If observations are missing, it also shows the observed denominator and missing count. For example, 1/1 observed with 1/2 planned means one confirmed success and one unknown. Refusal checks remain separate. A known loss blocks the change even when another observation is missing. Check the gaps before accepting a repair.

Reports omit raw question text but include IDs, stage names and an evidence digest. Keep the original pair privately for replay.

`verify PAIR DIRECTORY` rebuilds all three files in memory and requires exact bytes with no extra files. Use the same Retrieval Replay build. It ignores any old embedded report and checks consistency with the supplied observations. It cannot authenticate the writer. Both report commands preserve the decision exit code on success. A changed report returns INCONCLUSIVE.

`repair BROKEN FIXED` requires a reproducible HOLD followed by a comparison with the same validated plan and baseline, including stages. A changed requirement, incomplete capture or different baseline leaves the repair unverified. A persistent miss can remain after a verified repair. The command never deploys changes.

| Exit and verdict | Action |
| --- | --- |
| 0 PASS | Review any persistent MISS separately. The total excludes questions requiring refusal. |
| 1 HOLD | Resolve conflicting editions or scope drift in typed evidence. Restore missing required context, lost first-place or protected-window evidence, correct a new false refusal or restore a lost correct refusal. An ID outside the allowlist stops processing without export. Check the service's reader permissions. |
| 2 INCONCLUSIVE | Check unavailable or inconsistent typed flags. Restore missing context observations or rankings, correct malformed input, check endpoints or choose a fresh writable output path. Repeat only after checking whether earlier requests reached the service. |

Missing ranks alone give exit 2. A confirmed rank loss, context violation or typed conflict takes priority and gives exit 1. A scope violation blocks the run as soon as detected. The CLI is the supported interface for this preview. The Python modules and JSON format may change.
