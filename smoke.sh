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
    for scenario in conflict recovered; do
        d="$run-$scenario"
        expected=0
        typed=PASS
        if [[ $scenario == conflict ]]; then expected=1; typed=HOLD; fi
        expect "$expected" "$bin/python" -IB examples/turns.py "$scenario" "$d"
        "$bin/retrieval-replay" diff "$d/before.jsonl" "$d/after.jsonl" --plan "$d/plan.json" --html "$d/diff.html" | grep -F "Rank protection PASS | Typed evidence $typed"
        grep -qF "Typed evidence $typed" "$d/diff.html"
    done
    "$bin/retrieval-replay" demo repaired | grep -F 'PASS | no new loss'
    expect 1 "$bin/retrieval-replay" report examples/handover.json "$run" >/dev/null
    expect 1 "$bin/retrieval-replay" verify examples/handover.json "$run" | grep -F 'VERIFIED | HOLD'
done
"$work/wheel/bin/python" -I -B -m unittest discover -s tests -v
