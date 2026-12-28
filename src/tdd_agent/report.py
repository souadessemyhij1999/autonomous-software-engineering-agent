"""Write the benchmark report as Markdown and as a self-contained HTML page."""

from __future__ import annotations

import html
import json
from pathlib import Path

from .bench import load_records
from .metrics import summarize, workflow_order

ROWS = [
    ("Runs (tasks x repeats)", "runs", "{}"),
    ("Solved", "solved", "{}"),
    ("Final success rate", "success_rate", "{:.1f} %"),
    ("First-attempt success", "first_attempt_rate", "{:.1f} %"),
    ("Acceptance tests passed (final attempts)", "tests_passed_rate", "{:.1f} %"),
    ("Solved only after repair", "repaired_successes", "{}"),
    ("Mean attempts per run", "mean_attempts", "{:.2f}"),
    ("Mean repairs when solved", "mean_repairs_when_solved", "{:.2f}"),
    ("Mean model calls per run", "mean_llm_calls", "{:.1f}"),
    ("Median runtime per run", "median_runtime_s", "{:.1f} s"),
    ("Tokens per run", "tokens_per_run", "{:,}"),
    ("Tokens per solved task", "tokens_per_success", "{:,}"),
    ("Estimated cost per solved task", "cost_per_success_usd", "${:.4f}"),
    ("Regression rate (repairs)", "regression_rate", "{:.1f} %"),
    ("Generated-test precision", "generated_test_precision", "{:.1f} %"),
]

WORKFLOW_NAMES = {
    "A": "A: single pass",
    "B": "B: single agent + repairs",
    "C": "C: specialised agents",
    "A*": "A: single pass (held-out)",
    "B*": "B: single agent (held-out)",
    "C*": "C: specialised (held-out)",
}


def _fmt(value, pattern: str) -> str:
    if value is None:
        return "n/a"
    try:
        return pattern.format(value)
    except (ValueError, TypeError):
        return str(value)


def load_run(run_dir: str | Path) -> tuple[dict, list[dict], dict]:
    run_dir = Path(run_dir)
    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    records = load_records(run_dir)
    prices = meta.get("pricing_usd_per_million_tokens", {})
    summary = summarize(records, (prices.get("input", 0.0), prices.get("output", 0.0)))
    return meta, records, summary


def _model_line(meta: dict) -> str:
    m = meta.get("model", {})
    bits = [f"{m.get('backend', '?')} / {m.get('model', '?')}"]
    for k in ("parameter_size", "quantization", "ollama_version"):
        if m.get(k):
            bits.append(f"{k.replace('_', ' ')} {m[k]}")
    bits.append(f"temperature {m.get('temperature', 0)}")
    return ", ".join(bits)


def is_mock(meta: dict) -> bool:
    return meta.get("model", {}).get("backend") == "mock"


def markdown_report(meta: dict, summary: dict) -> str:
    wfs = summary["workflows"]
    keys = sorted(wfs, key=workflow_order)
    out = ["# Benchmark report", ""]
    if is_mock(meta):
        out += [
            "> **Scripted mock backend.** The replies are fixed files, so these numbers only show that the",
            "> pipeline works end to end. They say nothing about how well any workflow performs.",
            "",
        ]
    machine = meta.get("machine", {})
    out += [
        f"- Model: {_model_line(meta)}",
        f"- Started: {meta.get('started', '?')}, tool {meta.get('tool_version', '?')}, commit {meta.get('git_commit', '?')}",
        f"- Prompts: version {meta.get('prompt_version', '?')}; sandbox: {meta.get('sandbox', {}).get('kind', '?')}",
        f"- Machine: {machine.get('platform', '?')}, {machine.get('cpu_count', '?')} CPUs, Python {machine.get('python', '?')}",
        f"- Tasks: {len(meta.get('tasks', []))}, repeats: {meta.get('repeats', 1)}",
        "",
        "## Results",
        "",
        "| Metric | " + " | ".join(WORKFLOW_NAMES.get(k, k) for k in keys) + " |",
        "|---|" + "---:|" * len(keys),
    ]
    for label, field, pattern in ROWS:
        out.append(f"| {label} | " + " | ".join(_fmt(wfs[k].get(field), pattern) for k in keys) + " |")
    if any(wfs[k]["tokens_estimated"] for k in keys):
        out += ["", "_Token counts are estimated from text length (the backend did not report usage)._"]
    out += ["", "## Why runs failed", "", "Final category of every unsolved run:", ""]
    cats = sorted({c for k in keys for c in wfs[k]["final_failures"]})
    if cats:
        out += ["| Category | " + " | ".join(keys) + " |", "|---|" + "---:|" * len(keys)]
        for c in cats:
            out.append(
                f"| {c.replace('_', ' ')} | " + " | ".join(str(wfs[k]["final_failures"].get(c, 0)) for k in keys) + " |"
            )
    else:
        out.append("Every run was solved.")
    out += [
        "",
        "## Per task",
        "",
        "Solved runs / runs, with mean attempts in brackets.",
        "",
        "| Task | Difficulty | " + " | ".join(keys) + " |",
        "|---|---|" + "---:|" * len(keys),
    ]
    for task_id, cells in summary["tasks"].items():
        diff = next(iter(cells.values())).get("difficulty", "")
        row = []
        for k in keys:
            cell = cells.get(k)
            row.append(
                ""
                if not cell
                else f"{'✓' if cell['solved'] == cell['runs'] else ('✗' if cell['solved'] == 0 else '~')} "
                f"{cell['solved']}/{cell['runs']} ({cell['mean_attempts']:.1f})"
            )
        out.append(f"| {task_id} | {diff} | " + " | ".join(row) + " |")
    if keys and max(len(wfs[k]["success_rate_by_repeat"]) for k in keys) > 1:
        out += ["", "## Variability across repeats", ""]
        for k in keys:
            rates = ", ".join(f"{r:.0f} %" for r in wfs[k]["success_rate_by_repeat"])
            out.append(f"- {WORKFLOW_NAMES.get(k, k)}: {rates} (std {wfs[k]['success_rate_stdev']:.1f} points)")
    return "\n".join(out) + "\n"


_CSS = """
:root{--ink:#191919;--ink2:#666;--grid:#e6e6e6;--blue:#257de0;--orange:#f47230;--good:#0aac23;--bad:#dc3c3d;--bg:#fafaf7}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;color:var(--ink);background:var(--bg)}
main{max-width:1040px;margin:0 auto;padding:32px 24px 64px}h1{font-size:28px;margin:0 0 4px}h2{font-size:19px;margin:36px 0 12px}
.meta{color:var(--ink2);font-size:13px}.warn{background:#fff4ec;border-left:4px solid var(--orange);padding:10px 14px;margin:16px 0;font-size:14px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin-top:20px}
.card{background:#fff;border:1px solid var(--grid);border-radius:10px;padding:16px}.card .k{font-size:13px;color:var(--ink2)}
.card .v{font-size:30px;font-weight:650;margin-top:2px}.card .s{font-size:12px;color:var(--ink2)}
.bar{height:8px;background:var(--grid);border-radius:4px;margin-top:10px;overflow:hidden}.bar i{display:block;height:100%;border-radius:4px}
table{border-collapse:collapse;width:100%;background:#fff;border:1px solid var(--grid);border-radius:10px;overflow:hidden;font-size:14px}
th,td{padding:7px 12px;border-bottom:1px solid var(--grid);text-align:right}th:first-child,td:first-child{text-align:left}
th{background:#f3f3ef;font-weight:600}tr:last-child td{border-bottom:0}.ok{color:var(--good);font-weight:600}.no{color:var(--bad);font-weight:600}
.part{color:var(--orange);font-weight:600}footer{margin-top:40px;color:var(--ink2);font-size:12px}
"""
_COLORS = {"A": "#9aa0a6", "B": "#257de0", "C": "#f47230"}


def html_report(meta: dict, summary: dict) -> str:
    e = html.escape
    wfs = summary["workflows"]
    keys = sorted(wfs, key=workflow_order)
    cards = []
    for k in keys:
        w = wfs[k]
        color = _COLORS.get(k[0], "#257de0")
        cards.append(
            f'<div class="card"><div class="k">{e(WORKFLOW_NAMES.get(k, k))}</div>'
            f'<div class="v">{w["success_rate"]:.0f}%</div>'
            f'<div class="s">{w["solved"]}/{w["runs"]} solved, {w["first_attempt_rate"]:.0f}% on the first attempt</div>'
            f'<div class="bar"><i style="width:{w["success_rate"]}%;background:{color}"></i></div></div>'
        )
    rows = "".join(
        f"<tr><td>{e(label)}</td>" + "".join(f"<td>{e(_fmt(wfs[k].get(field), pattern))}</td>" for k in keys) + "</tr>"
        for label, field, pattern in ROWS
    )
    head = "".join(f"<th>{e(WORKFLOW_NAMES.get(k, k))}</th>" for k in keys)
    task_rows = []
    for task_id, cells in summary["tasks"].items():
        diff = next(iter(cells.values())).get("difficulty", "")
        tds = []
        for k in keys:
            c = cells.get(k)
            if not c:
                tds.append("<td></td>")
                continue
            cls = "ok" if c["solved"] == c["runs"] else ("no" if c["solved"] == 0 else "part")
            mark = "✓" if cls == "ok" else ("✗" if cls == "no" else "~")
            tip = ", ".join(x or "passed" for x in c["final"])
            tds.append(
                f'<td title="{e(tip)}"><span class="{cls}">{mark}</span> {c["solved"]}/{c["runs"]} '
                f'<span class="meta">({c["mean_attempts"]:.1f})</span></td>'
            )
        task_rows.append(f"<tr><td>{e(task_id)}</td><td>{e(diff)}</td>{''.join(tds)}</tr>")
    cats = sorted({c for k in keys for c in wfs[k]["final_failures"]})
    cat_rows = (
        "".join(
            f"<tr><td>{e(c.replace('_', ' '))}</td>"
            + "".join(f"<td>{wfs[k]['final_failures'].get(c, 0)}</td>" for k in keys)
            + "</tr>"
            for c in cats
        )
        or f'<tr><td colspan="{len(keys) + 1}">Every run was solved.</td></tr>'
    )
    warn = (
        (
            '<div class="warn"><b>Scripted mock backend.</b> The replies are fixed files, so these numbers only show that '
            "the pipeline works end to end. They say nothing about how well any workflow performs.</div>"
        )
        if is_mock(meta)
        else ""
    )
    machine = meta.get("machine", {})
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Agent benchmark report</title><style>{_CSS}</style></head>
<body><main>
<h1>Agent benchmark report</h1>
<div class="meta">{e(_model_line(meta))} &middot; {len(meta.get("tasks", []))} tasks &middot; {meta.get("repeats", 1)} repeat(s)
&middot; sandbox {e(str(meta.get("sandbox", {}).get("kind", "?")))} &middot; prompts {e(str(meta.get("prompt_version", "?")))}</div>
{warn}
<div class="cards">{"".join(cards)}</div>
<h2>All metrics</h2><table><tr><th>Metric</th>{head}</tr>{rows}</table>
<h2>Why runs failed</h2><table><tr><th>Final category</th>{"".join(f"<th>{e(k)}</th>" for k in keys)}</tr>{cat_rows}</table>
<h2>Per task</h2><table><tr><th>Task</th><th>Difficulty</th>{"".join(f"<th>{e(k)}</th>" for k in keys)}</tr>{"".join(task_rows)}</table>
<footer>Started {e(str(meta.get("started", "?")))} &middot; commit {e(str(meta.get("git_commit", "?")))} &middot;
{e(str(machine.get("platform", "?")))}, Python {e(str(machine.get("python", "?")))}. Generated by tdd-agent.</footer>
</main></body></html>
"""


def write_reports(run_dir: str | Path) -> tuple[Path, Path, Path]:
    run_dir = Path(run_dir)
    meta, _, summary = load_run(run_dir)
    md = run_dir / "report.md"
    page = run_dir / "report.html"
    js = run_dir / "summary.json"
    md.write_text(markdown_report(meta, summary), encoding="utf-8")
    page.write_text(html_report(meta, summary), encoding="utf-8")
    js.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return md, page, js
