#!/usr/bin/env bash
# Run from the checkout or extracted sdist with Python 3.12 and uv 0.13.5.
set -euo pipefail
unset PYTHONPATH PYTHONHOME
export UV_OFFLINE=1 UV_PYTHON_DOWNLOADS=never PYTHONNOUSERSITE=1
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
uv build --out-dir "$work/dist"
mkdir "$work/suite"
tar -xzf "$work"/dist/*.tar.gz --strip-components=1 -C "$work/suite"
for entry in smoke.sh *.md docs tests benchmarks examples src; do
    diff -ru --exclude=__pycache__ "$entry" "$work/suite/$entry"
done
# Neither the checkout nor unpacked package may supply imports, including in children.
mv "$work/suite/src" "$work/excluded-src"
cd "$work/suite"
expect() {
    local expected=$1 status=0
    shift
    "$@" || status=$?
    test "$status" -eq "$expected"
}
for kind in wheel sdist; do
    if [[ $kind == wheel ]]; then artifact=("$work"/dist/*.whl); else artifact=("$work"/dist/*.tar.gz); fi
    uv venv --python 3.12 "$work/$kind"
    bin="$work/$kind/bin"
    uv pip install --python "$bin/python" --no-deps "${artifact[@]}"
    "$bin/python" -IB - <<'PY'
from pathlib import Path
import sysconfig
import retrieval_replay.cli as cli
path = Path(cli.__file__).resolve()
assert path.is_relative_to(Path(sysconfig.get_path("purelib")).resolve()), path
print("Installed CLI", path)
PY
    run="$work/$kind-run"
    "$bin/python" -IB benchmarks/grounding.py --example "$run-ground"
    expect 1 "$bin/retrieval-replay" ground "$run-ground/capture.jsonl" --plan "$run-ground/approved.json" --format sarif |
        grep -F '"ruleId": "citation-drift"' >/dev/null
    "$bin/python" -IB examples/compare.py "$run-pairs"
    expect 1 "$bin/retrieval-replay" ablate "$run-pairs/changed.json" --format json |
        grep -F '"rerank_loss": ["rank"]'
    "$bin/retrieval-replay" ablate "$run-pairs/repaired.json" --format markdown | grep -F '## PASS'
    for scenario in clean drift conflict missing recovered; do
        d="$run-$scenario"
        rank=0 typed=0
        case "$scenario" in
            drift) rank=1 typed=1 ;;
            conflict) typed=1 ;;
            missing) rank=2 typed=2 ;;
        esac
        verdict=(PASS HOLD INCONCLUSIVE)
        label="Rank protection ${verdict[rank]} | Typed evidence ${verdict[typed]}"
        expect "$typed" "$bin/python" -IB examples/turns.py "$scenario" "$d" |
            grep -F 'opened 4/6 bodies | denied reads 0 | expiry-day reads 0'
        expect "$typed" "$bin/retrieval-replay" diff "$d/before.jsonl" "$d/after.jsonl" \
            --plan "$d/plan.json" --html "$d/diff.html" | grep -F "$label"
        grep -qF "Typed evidence ${verdict[typed]}" "$d/diff.html"
        grep -qF '</html>' "$d/diff.html"
    done
    expect 1 "$bin/python" -IB examples/turns.py replay "$run-conflict" |
        grep -F 'HOLD t2 conflicting fee values 17, 26'
    "$bin/retrieval-replay" demo repaired | grep -F 'PASS | no new loss'
    expect 1 "$bin/retrieval-replay" report examples/handover.json "$run" >/dev/null
    expect 1 "$bin/retrieval-replay" verify examples/handover.json "$run" | grep -F 'VERIFIED | HOLD'
done
"$work/wheel/bin/python" -I -B -m unittest discover -s tests -v
