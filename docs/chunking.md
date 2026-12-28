# What should one search result contain?

[System map](map.md) · [Search choices](search.md) · [Inspect final evidence](field-guide.md#inspect-the-packed-bytes)

When you split a document into passages for search, the best match can leave out a condition the reader needs. The **retrieval unit** is what the index can find. The **evidence unit** is what the reader needs to interpret it. A short clause may work well for search even when the answer needs the whole section.

Consider a pool notice. The first line about the north pool says it opens at six. The next says it closes on race days. To answer “When does the north pool open?” you need to know whether search found both lines and whether both fit in the request.

## Locate the loss before changing the split

The [offline example](../examples/chunks.py) numbers four lines from zero. Line 0 is a heading, 1 gives the north opening time, 2 the race-day closure and 3 the south opening time. The exercise requires lines 1 and 2. A simple scorer counts distinct query words shared with each group and selects one group. The packer then adds whole lines in order with a single LF between them.

**Predict first.** If the exception disappears, which trace would justify expanding the retrieval unit? Which trace would justify changing the request budget? Run from the source root with Python 3.12.

```sh
python3 -ESB examples/chunks.py --bytes 45
python3 -ESB examples/chunks.py --bytes 44
python3 -ESB examples/chunks.py --bytes 24
python3 -ESB examples/chunks.py --bytes 23
```

<details>
<summary>Check the boundary and choose an intervention</summary>

| Grouping | Bytes allowed | Retrieved | Packed | Decision |
| --- | ---: | --- | --- | --- |
| Fixed pairs | 45 or 44 | 0, 1 | 0, 1 | Abstain. The exception never entered the winner. |
| Section | 45 | 1, 2 | 1, 2 | Complete. |
| Section | 44 or 24 | 1, 2 | 1 | Abstain. Selection succeeded and assembly lost the exception. |
| Section | 23 | 1, 2 | Empty | Abstain. Even the opening line cannot fit. |

The two required lines take 45 UTF-8 bytes, including the line break (24 + 1 + 20). At 44 bytes the section still wins, but the request has no room for the second line. Rebuilding the index would leave that shortage intact. With fixed pairs, even a larger budget cannot help because the selected pair ends at line 1. Try the section boundary or retrieve a neighboring span with verified scope.

</details>

The example uses one synthetic notice with hand-marked sections and requirements. It shows what follows from those choices. It does not discover sections, parse a PDF, run a language model or estimate an optimal chunk size.

## Preserve meaning through extraction

Start with a human-readable source revision and work forward. For a table, trace a number back to the row label, column header, unit and page that make it true.

| Source | Smallest useful check | Stop or repair |
| --- | --- | --- |
| Handbook | Compare the section path, negation, exception and dates against the rendered page. | Restore lost headings or reading order before indexing. |
| Repeated table | Change only the second page from USD per order to USD per item. Keep code and amount fixed. | Resolve the page-local header. Inherit only on an explicit continuation with an unambiguous predecessor. Otherwise return unknown. |
| Scan or diagram | Check a reference region against extracted text, including arrows, decimal signs and footnotes. | Keep the image region available for review. Try OCR or layout-aware extraction only where text extraction fails. |

For a reproducible extraction, retain the source ID and revision, a digest of the original file, parser version and options, page or section, and offsets into a named representation. A character offset into normalized text cannot locate a byte range in the original PDF. Keep a mapping when joining wrapped lines or normalizing whitespace. Distinguish extraction failure from an intentionally blank page.

Give a new passage a distinct identity when its revision or boundaries change. Keep the parent and source span so evaluation can follow the same fact across re-chunking. Reconcile expected pages and spans against indexed records, including deletions. A file digest alone cannot detect two parsers producing different text from identical input.

### Where did the unit disappear?

A customer asks for the East fee on two crates. Page 2 of the approved schedule `M7` shows this row. The heading supplies the unit and the column supplies the region.

| Route | East (USD per crate) | West (USD per crate) |
|---|---:|---:|
| Ferry | 3 | 7 |

A search finds `M7` and the answer says $14. Do you need a better table reader? **First predict** which change a new extractor could fix. All cases below keep the source page, row and ranked ID fixed.

Run this example with Python 3.12. It uses hand-built snapshots of the extracted row and the final request. It computes the total each snapshot supports. It does not parse a PDF or run a model.

```sh
python3 -ESB - <<'PY'
east, west = "East (USD per crate)", "West (USD per crate)"
original = [(east, 3), (west, 7)]
swapped = [(west, 3), (east, 7)]
bare = [("East", 3), ("West", 7)]

def fee(row):
    values = [value for label, value in row if label == east]
    return 2 * values[0] if len(values) == 1 else "unknown"

for case, extracted, delivered in [
    ("intact", original, original),
    ("read", swapped, swapped),
    ("render", original, swapped),
    ("move", original[::-1], original[::-1]),
    ("clip", original, bare),
]:
    print(case, fee(extracted), fee(delivered))
PY
```

<details>
<summary>Find the first mismatch with the page</summary>

| Case | Extracted total | Delivered total | Next action |
|---|---:|---:|---|
| Intact | $6 | $6 | If the answer still says $14, inspect the calculation and displayed answer. |
| Read | $14 | $14 | The reader attached the wrong heading. Repair extraction and rebuild affected passages. |
| Render | $6 | $14 | The request builder paired labels with the wrong cells. Fix that pairing and replay the same hits. |
| Move | $6 | $6 | Whole columns moved together. Accept the new order. |
| Clip | $6 | Unknown | The request dropped “per crate.” Restore the unit before multiplying. |

The two $14 requests look identical. Without the extracted row you cannot tell which component to repair. If the final request was never recorded, leave delivery unresolved. Replay can compare recorded IDs. This check also needs the actual labels and values.

</details>

For a regular export, carry each header with its value and check the pair against an approved row. Checking only that the words “East” and “West” survived would miss both swaps. If merged headings or page breaks defeat that rule, try a layout-aware reader on those pages. Keep the region coordinates so a reviewer can check which heading spans each cell. Compare correct bindings and abstentions on the same pages at the same request budget. Pay for extra processing and region review only if it fixes missed bindings without breaking the column-move control.

[Trace the delivered claim](operations.md#trace-a-fee-to-the-exact-lines) when the correct words arrived. [Choose a different experiment](optimization.md#choose-the-next-experiment) if the passage never ranked.

## Choose a boundary and a fallback

| Starting method | When it works | What to measure before keeping it |
| --- | --- | --- |
| Fixed windows | Uniform prose without dependable headings | Count splits through conditions. Try modest overlap and measure repeated input bytes and duplicate hits. |
| Structural sections | Manuals, contracts, headings with scoped exceptions | Check that headings attach to the correct body. Split oversized sections at subheadings, retaining the scope. |
| Parent and child | A short phrase retrieves well but needs nearby context | Compare direct section retrieval with child retrieval followed by expansion. Measure complete evidence after packing and extra reads. |
| Table rows with inherited headers | Each row has a stable key and clear units | Verify exact cell, currency, unit and effective date. Prefer a keyed lookup for authoritative structured values. |

For **parent expansion**, search permitted children, resolve each hit to the same parent revision, then authorize the additional span before reading it. Merge overlapping spans by source and position. Keep the hit location for citation. If a parent crosses a permission boundary, restrict expansion to permitted material and abstain if a necessary qualification is unavailable. Test a revoked parent and an amended parent against an already indexed child.

## When the section boundary is unreliable

Use the same notice to compare these **designs**. Only fixed pairs and the hand-marked section run in the example. Allow one search hit and 45 UTF-8 bytes of final evidence. Log the original line numbers after any expansion. A useful hit delivers lines 1 and 2 together. At 44 bytes even a perfect grouping needs a different delivery plan.

| Choice | What it needs | Failure to look for on the notice | Check at the same budget |
| --- | --- | --- | --- |
| [Recursive splitting](https://docs.langchain.com/oss/python/integrations/splitters/recursive_text_splitter) | Ordered separators and a size limit in a named unit. Try paragraphs, then lines, then words. | A short heading fits beside line 1 and pushes the exception into the next group. | Inspect the actual cut. Compare keeping the heading as metadata with including its bytes in the passage. |
| Sentence boundaries | A sentence splitter suited to the language and reliable reading order. | “Closed on race days.” stands alone and names no pool. | Compare one sentence with the same hit plus its next sentence. Check that the north exception never attaches to the south rule. |
| [Semantic boundaries](https://developers.llamaindex.ai/python/framework-api-reference/node_parsers/semantic_splitter/) | An embedding model and a threshold for changes between neighboring sentence groups. | A shift from hours to races can look like a new topic. | Freeze the threshold on other notices. Record whether the cut falls before the exception or before the south rule, plus embedding work. |
| [Late chunking](https://arxiv.org/abs/2409.04701) | A long-context encoder exposing token vectors and a mapping from tokens to spans. | The exception vector can reflect the north rule while the stored text still omits it. | Hold spans fixed. Compare encoding each separately with encoding the permitted notice together and then averaging token vectors within each span. Check rank and delivered lines separately. |

Late chunking changes **when context enters the vector**. [Prefixing a passage with a short description](https://www.anthropic.com/research/contextual-retrieval) changes the text indexed for each passage. Parent expansion changes what the reader receives after search. Keep generated descriptions separate from source evidence. If only one sentence can be returned, better vectors alone cannot deliver both sentences. Try the section or a permitted neighbor first.

Late chunking pools a span into one vector at indexing time. [Late interaction](paths.md) keeps multiple vectors for matching at query time. A [cross-encoder](cross-encoders.md) reads the query and each shortlisted passage together to score the pair. None of these steps automatically appends a missing line.

Keep authorization boundaries intact even during embedding. Split differently restricted text before joint encoding. If a neighboring rule changes, rebuild the affected context window and compare the old and new revisions before switching indexes.

## Tune size first, then overlap

Keep one hit and 45 bytes. Start with two lines per window and zero overlap. Use [the same scorer and packer](../examples/chunks.py) to vary one setting at a time. The table shows the groups passed to `trace(groups, 45)` and the result for this notice.

| Lines / overlap | Groups in source order | Winning lines | Packed lines |
| --- | --- | --- | --- |
| 2 / 0 | `[[0,1],[2,3]]` | 0, 1 | 0, 1 |
| 1 / 0 | `[[0],[1],[2],[3]]` | 1 | 1 |
| 3 / 0 | `[[0,1,2],[3]]` | 0, 1, 2 | 0, 1 |
| 2 / 1 | `[[0,1],[1,2],[2,3]]` | 0, 1 | 0, 1 |

A three-line window retrieves the exception, but the heading takes up space the exception needs in the request. Overlap creates a window with both required lines. Why does the scorer still choose the heading and the opening time?

From the source root, reverse the order of the windows while keeping the lines within each window in order. Each call returns the winning lines and the packed lines.

```sh
python3 -ESB - <<'PY'
from examples.chunks import trace

windows = [[0, 1], [1, 2], [2, 3]]
print(trace(windows, 45))
print(trace(windows[::-1], 45))
PY
```

In source order, the result is `([0, 1], [0, 1])`. Reversing the windows gives `([1, 2], [1, 2])`. Both windows match the same three query words. The scorer keeps the first tied window it encounters. Only the second run includes the race-day closure. The section split delivers both lines at 45 bytes without relying on that tie or duplicating text.

For longer prose, try 256 tokens with no overlap, then 128 and 512 if the encoder can fit them with any added text. Use its tokenizer. Compare complete delivered evidence on development questions. At the best size, try 10% overlap only if a split still separates required spans. Count new losses, duplicate bytes and index growth. Keep zero overlap on a tie. Confirm the choice once on untouched questions. These starting values still need validation on your corpus.

## Compare two designs fairly

Freeze a set of answer claims with source spans independent of chunk IDs. Include a short fact, a cross-boundary exception and a similar heading in another section. Build two indexes from the same authorized snapshot. Keep the query, retrieval depth, encoder and final input budget fixed. Record both retrieved and packed support. Larger passages can buy more source coverage per hit, so report retrieved bytes as well as hit counts.

- Count questions with every required span retrieved, then with every span delivered, over the same answerable questions. Record missing observations separately.
- Measure index count and bytes, duplicated source coverage, expansion reads and end-to-end delay. Use source offsets to distinguish overlap from legitimate repeated wording.
- Inspect the embedding tokenizer’s input limit separately from the reader’s request limit. Count headings and special tokens. A stored passage may keep an ending the embedding never represented.

Keep the simpler split if the alternative adds duplicates without rescuing required spans. If both retrieve the exception but only one delivers it, inspect [whole-passage packing](field-guide.md#inspect-the-packed-bytes) before changing encoders.

For implementation options, see [Azure AI Search, Chunk documents for vector search](https://learn.microsoft.com/en-us/azure/search/vector-search-how-to-chunk-documents). Treat sizing suggestions as starting points to measure on your own sources.
