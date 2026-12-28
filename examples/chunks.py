"""One query, two ways to index a notice. All rows are fictional and public."""

import argparse

ROWS = (
    "Pool hours",
    "North pool opens at six.",
    "Closed on race days.",
    "South pool opens at nine.",
)
QUERY = {"north", "pool", "opens"}
REQUIRED = {1, 2}


def trace(groups, limit):
    def score(ids):
        words = " ".join(ROWS[i] for i in ids).lower().split()
        return len(QUERY.intersection(words))

    winner = max(groups, key=score)
    packed = []
    for i in winner:
        trial = "\n".join(ROWS[j] for j in [*packed, i])
        if len(trial.encode("utf-8")) > limit:
            break
        packed.append(i)
    return winner, packed


def compare(limit):
    fixed = [list(range(i, i + 2)) for i in range(0, len(ROWS), 2)]
    by_section = [[0], [1, 2], [3]]
    for name, groups in (("fixed", fixed), ("section", by_section)):
        retrieved, packed = trace(groups, limit)
        decision = "complete" if REQUIRED.issubset(packed) else "abstain"
        print(f"{name} | retrieved {retrieved} | packed {packed} | {decision}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bytes", type=int, default=45, help="UTF-8 evidence budget")
    args = parser.parse_args()
    if args.bytes < 0:
        parser.error("budget must be nonnegative")
    compare(args.bytes)
