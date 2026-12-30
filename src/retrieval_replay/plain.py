"""A separate checklist over the same validated observations."""


def checklist(pair):
    failures = []
    protected = pair["plan"].get("protect_k", 1)
    for q in pair["plan"]["questions"]:
        key, valid = q["id"], q["valid"]
        a, b = pair["before"][key]["hits"], pair["after"][key]["hits"]
        old = a[0] if a else None
        new = b[0] if b else None
        match_all = q.get("match") == "all"
        sent = pair["after"][key].get("context_ids")
        if q.get("require_context") and sent is not None:
            expected = valid["after"]
            absent = sorted(doc for doc in expected if doc not in sent)
            if not expected and sent:
                failures.append(key + " expected empty context")
            elif match_all and absent:
                failures.append(key + " context missing: " + ", ".join(absent))
            elif expected and not match_all and len(absent) == len(expected):
                failures.append(key + " context requires one of: " + ", ".join(absent))
        if a is None or b is None:
            continue
        if match_all:
            lost = [
                doc
                for doc in a[:protected]
                if doc in valid["before"] and doc not in b[:protected]
            ]
            if lost:
                names = ", ".join(sorted(lost))
                failures.append(
                    f"{key} lost required evidence in top {protected}: {names}"
                )
        if old in valid["before"] and new not in valid["after"]:
            failures.append(key + " lost first result")
        elif (
            not match_all
            and set(a[:protected]).intersection(valid["before"])
            and not set(b[:protected]).intersection(valid["after"])
        ):
            failures.append(f"{key} lost top-{protected} evidence")
        elif valid["after"] and a and not b:
            failures.append(key + " new false refusal")
        elif not valid["after"] and not a and b:
            failures.append(key + " lost correct refusal")
    if failures:
        return 1, ["HOLD | " + ", ".join(failures) + " | restore and recheck"]
    return 0, ["PASS | no new loss on these checks"]
