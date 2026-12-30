"""Fixed garage exercise. Only edition IDs and typed claims enter this check."""

# Independent task contract. Both sites are readable. The follow-up refers to East.
TURNS = (
    ("t1", "Which garage handles the East permit?", "permit"),
    ("t2", "What is its fee?", "fee"),
)
# ID -> site, topic, answer. Two editions of the notice are tested separately.
PASSAGES = {
    "permit": ("east", "permit", "East"),
    "fee": ("east", "fee", "17"),
    "notice": ("east", "fee", "17"),
    "notice-v2": ("east", "fee", "26"),
    "notice-v3": ("east", "fee", "17"),
    "west": ("west", "fee", "26"),
    "retired": ("east", "fee", "13"),
    "denied": ("east", "fee", "12"),
}


def gate(rows):
    """Independent check of the actual selected passages for this fixed conversation."""
    if any(type(r) is not dict for r in rows) or [r.get("id") for r in rows] != [
        q[0] for q in TURNS
    ]:
        return 2, "missing or reordered turn"
    incomplete = ""
    for row, (key, _, required) in zip(rows, TURNS, strict=True):
        sent = row.get("context_ids")
        if sent is None:
            incomplete = incomplete or "context unobserved"
            continue
        if not isinstance(sent, list):
            incomplete = f"{key} unknown passage"
            continue
        known = [i for i in sent if type(i) is str and i in PASSAGES]
        unknown = len(known) != len(sent)
        if unknown:
            incomplete = f"{key} unknown passage"
        sent = known
        if set(sent).intersection({"retired", "denied"}):
            return 1, f"{key} ineligible passage"
        site, topic, expected = PASSAGES[required]
        if any(PASSAGES[i][:2] != (site, topic) for i in sent):
            observed = sorted({"/".join(PASSAGES[i][:2]) for i in sent})
            return 1, f"{key} scope drift from {site}/{topic} to {', '.join(observed)}"
        values = {PASSAGES[i][2] for i in sent}
        if len(values) > 1:
            return 1, f"{key} conflicting {topic} values " + ", ".join(sorted(values))
        if not unknown and values != {expected}:
            return 1, f"{key} missing required answer"
    return (2, incomplete) if incomplete else (0, "both turns supported")


def conflict(sent):
    """Report a disagreement only between claims about the same site and topic."""
    if sent is None or any(key not in PASSAGES for key in sent):
        return None
    claims: dict[tuple[str, str], set[str]] = {}
    for key in sent:
        site, topic, value = PASSAGES[key]
        claims.setdefault((site, topic), set()).add(value)
    return any(len(values) > 1 for values in claims.values())


def typed_result(pair):
    if "typed_evidence" not in pair["plan"]:
        return None
    rows = [
        {"id": q["id"], **pair["after"][q["id"]]} for q in pair["plan"]["questions"]
    ]
    code, reason = gate(rows)
    # A recorded flag can prompt investigation, never override the selected editions.
    for row in rows:
        observed = row.get("conflicting_passages")
        actual = conflict(row.get("context_ids"))
        if actual is None:
            if code == 1:
                reason += f" · {row['id']} incomplete passage evidence"
            continue
        if observed is None or observed != actual:
            issue = (
                "flag unavailable"
                if observed is None
                else "flag disagrees with selection"
            )
            if code == 0:
                code, reason = 2, f"{row['id']} {issue}"
            elif code == 1:
                reason += f" · {row['id']} {issue}"
    return ("PASS", "HOLD", "INCONCLUSIVE")[code], reason
