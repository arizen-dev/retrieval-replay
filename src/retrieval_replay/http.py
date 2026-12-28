"""A direct HTTP connection avoids proxies, redirects and host resolution by name."""

import http.client
import json
import re

from .evidence import LIMIT, SIDES, decode, observation, require, validate_plan


def port(url):
    match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/query", url)
    if not match or int(match[1]) > 65535:
        raise ValueError("expected http://127.0.0.1:PORT/query")
    return int(match[1])


def query(number, text, k, where):
    client = http.client.HTTPConnection("127.0.0.1", number, timeout=5)
    try:
        data = json.dumps({"text": text, "k": k, "trace": True}).encode()
        client.request("POST", "/query", data, {"Content-Type": "application/json"})
        response = client.getresponse()
        require(response.status == 200, f"{where}: expected HTTP 200")
        raw = response.read(LIMIT + 1)
    except (OSError, http.client.HTTPException):
        raise ValueError(f"{where}: HTTP request failed") from None
    finally:
        client.close()
    result = decode(raw)
    require(isinstance(result, dict), f"{where}: expected response object")
    return result


def capture(plan, before, after):
    scope = validate_plan(plan)
    ports = [port(before), port(after)]  # Check both endpoints before sending anything.
    pair = {"plan": plan}
    remaining = LIMIT
    for side, number in zip(SIDES, ports):
        pair[side] = {}
        for q in plan["questions"]:
            key = q["id"]
            where = f"{side}/{key}"
            row = query(number, q["text"], plan["k"], where)
            clean = observation(row, scope[side], plan["k"], where)
            remaining -= len(json.dumps(clean))
            require(remaining >= 0, "observations exceed 4 MiB")
            pair[side][key] = clean
    return pair
