"""Project a single exported retrieval onto plan ID and observed rank order."""

import re
from datetime import datetime

from .evidence import decode, require

INVALID = "unsupported or ambiguous retrieval record"


def obj(value):
    require(isinstance(value, dict), INVALID)
    return value


def one(value):
    require(isinstance(value, list) and len(value) == 1, INVALID)
    return obj(value[0])


def ranked(items, field):
    if items is None:
        return None  # Unobserved, distinct from an explicitly empty result.
    require(isinstance(items, list), INVALID)
    return [obj(item).get(field) for item in items]


def openai(row):
    require(
        row.get("object") == "response"
        and row.get("status") == "completed"
        and row.get("error") is None
        and row.get("incomplete_details") is None,
        INVALID,
    )
    output = row.get("output")
    require(isinstance(output, list), INVALID)
    calls = []
    for item in output:
        kind = obj(item).get("type")
        require(kind in ("file_search_call", "message", "reasoning"), INVALID)
        if kind == "file_search_call":
            calls.append(item)
    call = one(calls)
    require(call.get("status") == "completed", INVALID)
    return ranked(call.get("results"), "file_id")


def langsmith(row):
    require(row.get("run_type") == "retriever" and row.get("error") is None, INVALID)
    status = row.get("status", "success")
    if status is None:
        # Run.model_dump_json includes a null status even on finished runs.
        end = row.get("end_time")
        require(isinstance(end, str) and "T" in end, INVALID)
        try:
            datetime.fromisoformat(end)
        except ValueError:
            raise ValueError(INVALID) from None
    else:
        require(status == "success", INVALID)
    outputs = obj(row.get("outputs"))
    require(outputs.keys() == {"documents"}, INVALID)
    return ranked(outputs["documents"], "id")


def children(row, key):
    items = obj(row).get(key)
    require(isinstance(items, list) and items, INVALID)
    return items


def otlp(span):
    obj(span)
    code = obj(span.get("status", {})).get("code", 0)
    dropped = span.get("droppedAttributesCount", 0)
    require(
        type(code) in (int, str)
        and code in (0, 1, "STATUS_CODE_UNSET", "STATUS_CODE_OK")
        and type(dropped) is int
        and dropped == 0,
        INVALID,
    )
    attrs = span.get("attributes")
    require(isinstance(attrs, list), INVALID)
    values = {}
    indices = set()
    for attr in attrs:
        key = obj(attr).get("key")
        require(isinstance(key, str) and key not in values, INVALID)
        value = obj(attr.get("value"))
        values[key] = value
        if key.startswith("retrieval.documents"):
            match = re.fullmatch(r"retrieval\.documents\.([0-9]+)\.document\..+", key)
            if not match:
                raise ValueError(INVALID)
            indices.add(match[1])

    def string(key):
        entry = obj(values.get(key))
        require(
            entry.keys() == {"stringValue"} and isinstance(entry["stringValue"], str),
            INVALID,
        )
        return entry["stringValue"]

    require(string("openinference.span.kind") == "RETRIEVER", INVALID)
    metadata = obj(decode(string("metadata").encode()))
    # Count every observed document index, even if its ID was omitted.
    require(indices == {str(i) for i in range(len(indices))}, INVALID)
    hits = [string(f"retrieval.documents.{i}.document.id") for i in range(len(indices))]
    return metadata, hits or None


def adapt(row, format_name):
    """Yield every retrieval in a record. Never silently skip a mixed batch."""
    if format_name == "native":
        yield row
        return
    obj(row)
    markers = {
        "resourceSpans",
        "run_type",
        "class_name",
        "object",
        "hits",
        "context_ids",
        "stages",
    }
    require(len(markers.intersection(row)) == 1, INVALID)
    if format_name == "otlp":
        for resource in children(row, "resourceSpans"):
            for scope in children(resource, "scopeSpans"):
                for span in children(scope, "spans"):
                    metadata, hits = otlp(span)
                    yield {"id": metadata.get("question_id"), "hits": hits}
        return
    if format_name == "llamaindex":
        require(row.get("class_name") == "RetrievalEndEvent", INVALID)
        metadata = obj(row.get("tags"))
        nodes = row.get("nodes")
        require(nodes is None or isinstance(nodes, list), INVALID)
        hits = (
            None
            if nodes is None
            else [obj(obj(n).get("node")).get("id_") for n in nodes]
        )
    elif format_name == "langsmith":
        metadata = obj(obj(row.get("extra")).get("metadata"))
        hits = langsmith(row)
    else:
        require(format_name == "openai", INVALID)
        metadata = obj(row.get("metadata"))
        hits = openai(row)
    yield {"id": metadata.get("question_id"), "hits": hits}
