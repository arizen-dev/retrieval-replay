"""One Linux process, 100 independent comparisons of 100 paired questions."""

import io
import json
import resource
import sys
import tempfile
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path
from time import perf_counter

from retrieval_replay.cli import main


def capture(key, hits):
    return (
        json.dumps(
            {
                "object": "response",
                "status": "completed",
                "metadata": {"question_id": key},
                "output": [
                    {
                        "type": "file_search_call",
                        "status": "completed",
                        "results": [{"file_id": hit} for hit in hits],
                    }
                ],
            }
        )
        + "\n"
    )


def prepare(root, start):
    keys = [f"q{i}" for i in range(start, start + 100)]
    plan = root / f"{start}.json"
    before, after = (root / f"{start}-{side}.jsonl" for side in ("before", "after"))
    plan.write_text(
        json.dumps(
            {
                "k": 2,
                "allowed": {side: ["a", "b"] for side in ("before", "after")},
                "questions": [
                    {"id": key, "text": key, "valid": {"before": ["a"], "after": ["a"]}}
                    for key in keys
                ],
            }
        )
    )
    before.write_text("".join(capture(key, ["a", "b"]) for key in keys))
    after.write_text(
        "".join(
            capture(key, ["a", "b"] if i % 10 else ["b", "a"])
            for i, key in enumerate(keys)
        )
    )
    return ["diff", str(before), str(after), "--plan", str(plan), "--format", "openai"]


def measure():
    if not sys.platform.startswith("linux"):
        raise SystemExit("Peak RSS units here require Linux")
    with tempfile.TemporaryDirectory() as tmp:
        batches = [prepare(Path(tmp), i) for i in range(0, 10000, 100)]
        counts: Counter[str] = Counter()
        start = perf_counter()
        for args in batches:
            with redirect_stdout(io.StringIO()) as out:
                code = main(args)
            if code != 1:
                raise RuntimeError("expected a held batch")
            counts.update(
                line.split()[0]
                for line in out.getvalue().splitlines()
                if line.startswith(("OK q", "HOLD q"))
            )
        elapsed = perf_counter() - start
        if counts != {"OK": 9000, "HOLD": 1000}:
            raise RuntimeError(counts)
        print(
            json.dumps(
                {
                    "batches": len(batches),
                    "pairs": counts.total(),
                    "rows": counts,
                    "seconds": round(elapsed, 4),
                    "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    "python": sys.version.split()[0],
                }
            )
        )


if __name__ == "__main__":
    measure()
