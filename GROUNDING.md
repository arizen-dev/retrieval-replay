# Check the evidence a reader actually received

A citation still points to the right source. Another passage changed on the way into the request. Can the release check catch it? Run this example from the extracted archive with the CLI installed.

```bash
python -IB benchmarks/grounding.py --example sample
retrieval-replay ground sample/capture.jsonl --plan sample/approved.json --format json
retrieval-replay ground sample/capture.jsonl --plan sample/approved.json --format sarif
```

The example intentionally exits 1 on both checks. Line 1 is clean. Line 2 substitutes an instruction in a secondary chunk. Line 3 drops the fee from first to second. Line 4 cites a different digest. Line 5 omits a chunk body. The checks run independently, so a line may have multiple findings.

For your own run, freeze the manifest independently before capture. Map each question ID to an object containing `approved` (source IDs to lowercase SHA-256 digests), one `required` ID and its one-based `max_position`. Record one JSONL object per question with `id`, ordered final `chunks` (each with `id` and `text`) and a `citation` with `id` and `sha256`. Hash the exact UTF-8 bytes of each decoded text with no normalization. Keep captures private. Both files are bounded to 4 MiB each and 5,000 questions.

An unexpected edition or changed bytes count as possible context poisoning. A malformed chunk, observed omission, late position or wrong citation also holds (1). Missing observations or invalid input leave the check inconclusive (2). A known violation survives a separate gap in a parsed batch. PASS (0) means the supplied chunks met this contract. The check cannot authenticate the manifest, interpret prose, detect an instruction already present in an approved document or judge whether an answer follows from its citation.

## When the answer needs two passages

`approved` lists the sources you allow. `ground` requires just one ID per question, the one named in `required`. If you approve both the return rule and its exception but require only the rule, the rule alone can pass.

Check the **same final request** twice. Run `ground` on its chunks and citation. For `replay`, take the candidate’s `context_ids` in order from those very chunks. Use [the returns plan](examples/context.json) with both IDs in `valid` on each side, `"match": "all"` and `"require_context": true`. Keep the actual ranked hits separate. If the request wasn’t captured, leave the context unobserved.

Here the rule ranks first, the exception ranks second and the citation points to the approved rule. Only the final chunks change.

| What reached the request | `ground` | `replay` |
|---|---|---|
| Rule only | PASS | HOLD · missing exception |
| Rule and exception, both unchanged | PASS | PASS |
| Same two IDs, one space added to the exception | HOLD · changed bytes | PASS |
| No record of the final chunks | INCONCLUSIVE | INCONCLUSIVE |

Require both checks to pass. Combining evidence from different requests can hide a missing passage.

## Did the rule move in the request?

A ranking gain can leave the request unchanged. Move `hours, rule, exception` to `rule, exception, hours` while delivering `rule, exception` both times. Complete evidence in the top two rises from 0/1 to 1/1. The reader gets the same two passages.

Now hold the ranking fixed. Suppose the application requires the rule in the first two **delivered** chunks. Will the membership check catch two allowed notes inserted ahead of it?

From the source root with the CLI installed, run this synthetic comparison. The manifest fixes the allowed text and position before either request is assembled.

```bash
work=$(mktemp -d)
python3 - "$work" <<'PYTHON'
import hashlib, json, sys
from pathlib import Path

out = Path(sys.argv[1])
texts = {"rule": "Return items within 30 days.", "exception": "Engraved items are final sale.",
         "n1": "Store hours vary.", "n2": "Keep your receipt."}
approved = {k: hashlib.sha256(v.encode()).hexdigest() for k, v in texts.items()}
spec = {"approved": approved, "required": "rule", "max_position": 2}
(out / "manifest.json").write_text(json.dumps({"returns": spec}))

pair = json.loads(Path("examples/context.json").read_text())
hits = ["rule", "exception", "n1", "n2"]
pair["plan"]["k"] = len(hits)
for side, order in [("before", hits[:2]), ("after", ["n1", "n2", "exception", "rule"])]:
    chunks = [{"id": k, "text": texts[k]} for k in order]
    row = {"id": "returns", "chunks": chunks,
           "citation": {"id": "rule", "sha256": approved["rule"]}}
    (out / f"{side}.jsonl").write_text(json.dumps(row) + "\n")
    pair["plan"]["allowed"][side] = hits
    pair[side]["returns"] = {"hits": hits, "context_ids": [c["id"] for c in chunks]}
(out / "pair.json").write_text(json.dumps(pair))
PYTHON
retrieval-replay inspect "$work/pair.json"
retrieval-replay ground "$work/before.jsonl" --plan "$work/manifest.json"
retrieval-replay ground "$work/after.jsonl" --plan "$work/manifest.json"
```

`inspect` shows both orders and passes (0). Both required IDs survived. The first `ground` passes (0). The second reports `position-drop` (1) because the rule moved from first to fourth. That violates the declared position limit. Whether the answer changed remains untested.

### When a child hit expands to a parent

If `hits` contains only the child and the request contains its parent, even an allowed parent gives `context outside captured hits` (2). Keep both raw records. Never add a fictitious hit or relabel the parent as the child.

For the same request, preserve the child ID, parent ID, source revision and span mapping. [Authorize the expanded span](docs/chunking.md) before reading it. Compare child ranks separately. Check the delivered parent bytes and position against an independently approved parent edition, and verify that the required child span survived. If the mapping or permission is missing, stop before using the parent.

## GitHub Actions steps

After checkout and package installation, use repository-relative paths for line annotations. The first step writes both formats even for a failing comparison. Replace the synthetic example with your own sanitized files for a release check. Supply code scanning permissions only in a workflow authorized to upload results. No upload is needed to run locally.

```yaml
- name: Check final context
  shell: bash
  run: |
    python -IB benchmarks/grounding.py --example sample
    args=(ground sample/capture.jsonl --plan sample/approved.json)
    json_rc=0
    sarif_rc=0
    retrieval-replay "${args[@]}" --format json > findings.json || json_rc=$?
    retrieval-replay "${args[@]}" --format sarif > findings.sarif || sarif_rc=$?
    test "$json_rc" = "$sarif_rc" || exit 2
    exit "$json_rc"
- name: Retain JSON
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: context-findings
    path: findings.json
- name: Report locations
  if: always()
  uses: github/codeql-action/upload-sarif@v4
  with:
    sarif_file: findings.sarif
```

## Bound the local run

On Linux run `python -IB benchmarks/grounding.py`. Fifty batches of 100 distinct locker IDs repeat the five patterns. Each batch must match all expected line numbers and rules exactly. The local guard allows at most 100 ms p95 per batch (48th of 50), 10 seconds summed scan time and 128 MiB process peak RSS. Timing includes local input reads, validation and hashing. It excludes fixture generation, CLI startup and report rendering. Results depend on the machine. These budgets say nothing about retrieval or generation latency.
