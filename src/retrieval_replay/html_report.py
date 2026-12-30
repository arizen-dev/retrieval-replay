"""Render a validated Retrieval Replay report without loading resources or recomputing decisions."""

from base64 import b64encode
from hashlib import sha256
from html import escape

_ACTIONS = {
    "PASS": ("pass", "Review any remaining misses before release."),
    "HOLD": (
        "hold",
        "Pause the change. Address the reported loss and replay the comparison.",
    ),
    "INCONCLUSIVE": ("unknown", "Resolve the evidence gap and replay before deciding."),
}

_CSS = """
* { box-sizing: border-box }
body {
  margin: 0; background: #f5f6f2; color: #182f30;
  font: 1rem/1.55 system-ui, sans-serif; overflow-wrap: anywhere;
  --muted: #506564; --line: #cbd6d1; --accent: #205a55; --wash: #edf4f1;
}
.pass, .ok, .gain { --accent: #126049; --wash: #e4f5ea }
.hold { --accent: #982f20; --wash: #fff0e9 }
.unknown, .miss, .review { --accent: #784b09; --wash: #fff3d4 }
main { width: min(68rem, 92%); margin: auto; padding: 2rem 0 4rem }
header, .heading, .case-head { display:flex; flex-wrap:wrap; align-items:center; gap:.7rem }
header, .heading { justify-content:space-between }
header { border-bottom: 2px solid #183d39; padding-bottom: .85rem }
.brand { font: bold 1.65rem Georgia, serif; letter-spacing: -.04em }
.label, dt, header small, .status {
  color: var(--muted); font-size: .79rem; font-weight: 700;
  letter-spacing: .08em; text-transform: uppercase;
}
h1, h2, h3, p, dl, dd { margin: 0 }
h1 { margin: .25rem 0 .45rem; font-size: clamp(1.7rem, 6vw, 3.75rem);
  letter-spacing: -.035em; line-height: 1.15; color: var(--accent) }
h2 { font: bold 1.55rem/1.3 Georgia, serif }
h3 { font-size: 1.15rem; min-width: 0 }
.decision, article { background: white; border: 1px solid var(--line); border-radius: .75rem }
.decision { margin: 1.6rem 0 2.2rem; border-top: .35rem solid var(--accent) }
.lead, article, footer { padding: clamp(1rem, 3vw, 1.6rem) }
.lead { display:grid; grid-template-columns: 1fr 1fr; gap: 1rem; align-items:center }
.next { padding: 1rem; background: var(--wash); color: var(--accent); border-radius: .45rem }
.next strong, .finding strong { display: block; margin-bottom: .2rem }
.coverage { padding: 1.2rem clamp(1rem, 3vw, 1.6rem); border-top: 1px solid var(--line) }
.coverage p { margin: .5rem 0 .85rem; font-weight: 600 }
.grid { display:grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: .85rem }
.grid div { min-width:0; border-left: 3px solid var(--line); padding-left: .8rem }
dd, code { font: .94rem/1.55 ui-monospace, monospace; font-variant-numeric: tabular-nums }
dd { margin-top:.3rem }
.heading { margin: 1rem 0 }
.heading span, footer p, .match { color:var(--muted) }
article + article { margin-top:1rem }
.status { padding:.28rem .65rem; background:var(--wash); color:var(--accent);
  border-radius:.35rem; text-transform:none; letter-spacing:.03em }
.match { margin: .55rem 0 1.1rem }
.finding { margin: 1.1rem 0; padding-top: 1rem; border-top: 1px solid var(--line) }
details { margin-top:1rem; border-top:1px solid var(--line) }
summary { cursor:pointer; padding: .8rem .25rem; font-weight:650; color:#205a55 }
.decisions { display:grid; gap:.7rem; font-size:clamp(1.2rem,3vw,1.8rem) }
.decisions span { background:var(--wash); color:var(--accent); padding:.6rem; border-radius:.4rem }
a { color:#145960; text-underline-offset:.2em }
article:target { outline:3px solid #145960 }
summary:hover { text-decoration: underline }
a:focus-visible, summary:focus-visible { outline:3px solid #135ca0; outline-offset:2px }
.value { white-space: pre-wrap; unicode-bidi: plaintext }
footer { margin-top:2rem; border-top:2px solid var(--line); padding-inline:0 }
footer code { display:block; margin:.5rem 0 1.4rem; overflow-wrap:anywhere }
footer p { max-width:76ch; margin-top:.5rem }
@media (max-width: 42rem) {
  main { padding-top:1rem }
  .lead, .grid { grid-template-columns:minmax(0,1fr) }
  .decision { margin:1rem 0 1.5rem }
}
@media print {
  @page { margin: 15mm }
  body { background:white; font-size:10pt }
  main { width:auto; padding:0 }
  .lead, .grid { grid-template-columns: repeat(2,minmax(0,1fr)) }
  article, .decision, footer { break-inside:avoid }
  h2, h3, summary { break-after:avoid }
  details::details-content { content-visibility:visible; display:block }
  details > dl { display:grid }
  summary { list-style:none }
  .status, .next { border:1px solid currentColor }
}
"""


def _value(text: str) -> str:
    return (
        f'<span class="value">{escape(text) if text.strip() else "Not supplied"}</span>'
    )


def _comparison(row: dict, suffix: str = "") -> str:
    return (
        '<dl class="grid">'
        + "".join(
            f"<div><dt>{side.title()}</dt><dd>{_value(row[side + suffix])}</dd></div>"
            for side in ("before", "after")
        )
        + "</dl>"
    )


def _case(row: dict, number: int) -> str:
    status = row["status"]
    tone = (
        status.lower()
        if status in {"PASS", "OK", "GAIN", "HOLD", "MISS", "REVIEW"}
        else ""
    )
    if status == "INCONCLUSIVE":
        tone = "unknown"
    return f"""
<article id="row-{number}" aria-labelledby="case-{number}">
  <div class="case-head">
    <h3 id="case-{number}">{_value(row["id"])}</h3>
    <span class="status {tone}">{_value(status)}</span>
  </div>
  <p class="match"><strong>Match</strong> · {_value(row["match"])}</p>
  {_comparison(row)}
  <p class="finding"><strong>Finding</strong>{_value(row["finding"])}</p>
  <p class="next"><strong>Next action</strong>{_value(row["action"])}</p>
  <details open>
    <summary>Stage details for {_value(row["id"])}</summary>
    {_comparison(row, "_stages")}
  </details>
</article>"""


def render(report: dict) -> str:
    """Return one offline HTML document. All supplied evidence is plain text."""
    verdict = report["verdict"]
    tone, action = _ACTIONS[verdict]
    headline = (
        f'<p class="label">Release decision</p><h1 id="decision">{escape(verdict)}</h1>'
    )
    title = verdict
    typed_banner = links = ""
    if "typed" in report:
        status, reason = report["typed"]
        rank = report["rank_verdict"]
        title = f"{verdict} · Rank protection {rank} · Typed evidence {status}"
        typed_tone = _ACTIONS[status][0]
        headline = (
            f'<h1 class="decisions" id="decision">{escape(verdict)} <span class="{_ACTIONS[rank][0]}">Rank protection {escape(rank)}</span>'
            f'<span class="{typed_tone}">Typed evidence {escape(status)}</span></h1>'
        )
        if status == verdict and status != "PASS":
            action = (
                "Reconcile the selected editions before answering."
                if status == "HOLD"
                else "Obtain the missing or inconsistent turn evidence."
            )
        links = (
            '<nav aria-label="Turn evidence">'
            + " · ".join(
                f'<a href="#row-{i}">Inspect {escape(row["id"])}</a>'
                for i, row in enumerate(report["rows"], 1)
            )
            + "</nav>"
        )
        typed_banner = (
            f'<div class="coverage {typed_tone}"><h2 class="status">Selected turn evidence</h2>'
            f"<p>{escape(reason)}</p><p>Either check can block the change. A known violation takes priority over missing evidence.</p></div>"
        )
    rows = report["rows"]
    cases = "".join(_case(row, i) for i, row in enumerate(rows, 1))
    style_hash = b64encode(sha256(_CSS.encode()).digest()).decode("ascii")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'sha256-{style_hash}'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · Retrieval Replay evidence report</title>
<style>{_CSS}</style>
</head>
<body>
<main>
<header><span class="brand">Retrieval Replay</span><small>Retrieval evidence · Offline report</small></header>
<section class="decision {tone}" aria-labelledby="decision">
  <div class="lead">
    <div>{headline}</div>
    <p class="next"><strong>Next action</strong>{escape(action)}</p>
  </div>{typed_banner}
  <div class="coverage">
    <h2>Ranked window coverage</h2>
    <p>{_value(report["summary"])}</p>
    <dl class="grid">
      <div><dt>Protected window</dt><dd>Top {escape(str(report["protect_k"]))}</dd></div>
      <div><dt>Capture limit</dt><dd>Up to {escape(str(report["k"]))}</dd></div>
    </dl>
  </div>
</section>
<section aria-labelledby="cases">
  <div class="heading"><h2 id="cases">{"Rank and context by turn" if typed_banner else "Case evidence"}</h2>{links}
    <span>{len(rows)} {"case" if len(rows) == 1 else "cases"}</span></div>
  {cases or "<p>No case evidence supplied.</p>"}
</section>
<footer>
  <h2>Source identity</h2>
  <p>Evidence digest</p><code>{_value(report["digest"])}</code>
  <h2>Limits</h2>
  <p>Each case requires any one alternative or all listed sources. First place and refusal
  behavior still matter within a longer protected window. A pass can include existing misses.
  Coverage excludes refusals and missing observations. REVIEW marks possible filtering or
  truncation. Latency and cost are unmeasured.</p>
  <p>Ranked coverage does not show what reached the prompt. Where required, context IDs
  record the caller’s final selection. Stage changes can guide investigation.
  They cannot establish cause, verify document versions or permissions, or assess generated answers.</p>
</footer>
</main>
</body>
</html>"""
