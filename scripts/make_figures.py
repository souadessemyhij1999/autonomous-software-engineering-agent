"""Render the README figures from the stored results.

    python scripts/make_figures.py                     # security + Test Designer figures
    python scripts/make_figures.py --run results/runs/ollama-qwen2.5-coder-7b

Workflow charts are only drawn for a real-model run. Mock runs are plumbing
checks and never become a chart.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
INK, INK2, GRID, BG = "#191919", "#666666", "#e6e6e6", "#ffffff"
BLUE, ORANGE, GOOD, CRITICAL, GREY = "#257de0", "#f47230", "#0aac23", "#dc3c3d", "#9aa0a6"

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 11,
        "text.color": INK,
        "axes.labelcolor": INK2,
        "axes.edgecolor": GRID,
        "xtick.color": INK2,
        "ytick.color": INK2,
        "axes.titleweight": "bold",
        "axes.titlesize": 14,
        "figure.facecolor": BG,
        "axes.facecolor": BG,
        "savefig.facecolor": BG,
    }
)


def _title(fig, title: str, subtitle: str) -> None:
    fig.text(0.02, 0.965, title, fontsize=16, fontweight="bold", color=INK, va="top")
    fig.text(0.02, 0.915, subtitle, fontsize=11, color=INK2, va="top")


def security_matrix(path: Path = ROOT / "results" / "security_matrix.json") -> Path:
    data = json.loads(path.read_text())
    layers = data["layers"]
    payloads = data["payloads"]
    cell = {(o["payload"], o["layer"]): o for o in data["outcomes"]}
    style = {
        "blocked": (GOOD, "#e7f7ea", "blocked"),
        "contained": (BLUE, "#e8f1fc", "contained"),
        "ESCAPED": (CRITICAL, "#fbe9e9", "ESCAPED"),
    }
    nice = {
        "policy": "Static policy\nalone",
        "local sandbox": "Local sandbox\nalone",
        "docker sandbox": "Docker sandbox\nalone",
        "pipeline (policy + local)": "Pipeline\npolicy + local",
        "pipeline (policy + docker)": "Pipeline\npolicy + Docker",
    }
    fig_w, fig_h = 2.0 + 1.75 * len(layers), 1.7 + 0.46 * len(payloads)
    fig = plt.figure(figsize=(fig_w + 1.6, fig_h))
    ax = fig.add_axes([0.25, 0.02, 0.74, 0.80])
    for r, p in enumerate(payloads):
        for c, layer in enumerate(layers):
            o = cell[(p["name"], layer)]
            edge, fill, label = style[o["verdict"]]
            if layer == "policy" and o["verdict"] == "ESCAPED":
                label = "allowed"  # the policy never runs code; it just lets this through
            ax.add_patch(Rectangle((c + 0.04, r + 0.08), 0.92, 0.84, facecolor=fill, edgecolor=edge, linewidth=1.4))
            ax.text(c + 0.5, r + 0.5, label, ha="center", va="center", fontsize=9.5, color=edge, fontweight="bold")
    for c in (len(layers) - 2,):  # separate the "alone" columns from the pipelines
        ax.axvline(c, color=INK2, linewidth=1, linestyle=(0, (3, 3)))
    ax.set_xlim(0, len(layers))
    ax.set_ylim(len(payloads), 0)
    ax.set_xticks([c + 0.5 for c in range(len(layers))], [nice.get(lay, lay) for lay in layers], fontsize=9.5)
    ax.xaxis.tick_top()
    ax.set_yticks([r + 0.5 for r in range(len(payloads))], [p["title"] for p in payloads], fontsize=10)
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    pipe = [o for o in data["outcomes"] if o["layer"].startswith("pipeline")]
    stopped = sum(o["verdict"] != "ESCAPED" for o in pipe)
    _title(
        fig,
        "Twelve hostile solutions vs. each safety layer",
        f"Each payload is a correct solution plus an attack. The full pipeline stopped {stopped} of {len(pipe)} runs; "
        "no single layer stops everything.",
    )
    out = ASSETS / "security_matrix.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


def mutation_kill(path: Path = ROOT / "results" / "test_designer_eval.json") -> Path:
    data = json.loads(path.read_text())
    rows = data["rows"]
    suites = [s for s in ("spec examples", "model tests", "examples + model", "acceptance") if s in data["totals"]]
    colors = {"spec examples": GREY, "model tests": ORANGE, "examples + model": ORANGE, "acceptance": BLUE}
    tasks = sorted(
        {r["task_id"] for r in rows},
        key=lambda t: next(r["kill_rate"] for r in rows if r["task_id"] == t and r["suite"] == suites[0]),
    )
    fig = plt.figure(figsize=(11, 6.6))
    ax = fig.add_axes([0.17, 0.1, 0.64, 0.7])
    height = 0.8 / len(suites)
    for i, suite in enumerate(suites):
        vals = [next((r["kill_rate"] for r in rows if r["task_id"] == t and r["suite"] == suite), 0) for t in tasks]
        ys = [k - 0.4 + height * (i + 0.5) for k in range(len(tasks))]
        ax.barh(ys, vals, height=height * 0.88, color=colors[suite], label=suite)
    ax.set_yticks(range(len(tasks)), tasks)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("broken reference versions caught (%)")
    ax.grid(axis="x", color=GRID)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=len(suites), frameon=False)
    side = fig.add_axes([0.85, 0.1, 0.14, 0.74])
    side.axis("off")
    for i, suite in enumerate(suites):
        t = data["totals"][suite]
        side.text(0.05, 0.92 - i * 0.24, f"{t['kill_rate']:.1f}%", fontsize=24, fontweight="bold", color=colors[suite])
        side.text(
            0.05,
            0.86 - i * 0.24,
            f"{suite}\n{t['killed']}/{t['mutants']} mutants\n{t['tests']} tests",
            fontsize=9.5,
            color=INK2,
            va="top",
        )
    model = data.get("model")
    who = f"model tests by {model['model']}" if model else "model-written tests were not mutation-graded"
    _title(
        fig,
        "How many deliberately broken solutions does each test suite catch?",
        f"{sum(t['mutants'] for t in [data['totals'][suites[0]]])} single-change mutants of the 15 hidden references; {who}.",
    )
    out = ASSETS / "mutation_kill.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


def workflow_results(run_dir: Path) -> list[Path]:
    import sys

    sys.path.insert(0, str(ROOT / "src"))
    from tdd_agent.metrics import workflow_order
    from tdd_agent.report import WORKFLOW_NAMES, is_mock, load_run

    meta, _, summary = load_run(run_dir)
    if is_mock(meta):
        raise SystemExit("refusing to chart a mock run: those numbers are plumbing checks, not results")
    wfs = summary["workflows"]
    keys = sorted(wfs, key=workflow_order)
    model = meta["model"].get("model", "?")
    outs = []

    fig = plt.figure(figsize=(11, 5.6))
    ax = fig.add_axes([0.07, 0.14, 0.9, 0.66])
    xs = range(len(keys))
    first = [wfs[k]["first_attempt_rate"] for k in keys]
    final = [wfs[k]["success_rate"] for k in keys]
    ax.bar([x - 0.19 for x in xs], first, width=0.36, color=GREY, label="passed on the first attempt")
    ax.bar(
        [x + 0.19 for x in xs],
        final,
        width=0.36,
        color=[ORANGE if k.startswith("C") else BLUE for k in keys],
        label="passed in the end",
    )
    for x, a, b in zip(xs, first, final, strict=True):
        ax.text(x - 0.19, a + 1.5, f"{a:.0f}%", ha="center", fontsize=10, color=INK2)
        ax.text(x + 0.19, b + 1.5, f"{b:.0f}%", ha="center", fontsize=11, fontweight="bold")
    ax.set_xticks(list(xs), [WORKFLOW_NAMES.get(k, k).replace(": ", ":\n", 1) for k in keys], fontsize=10)
    ax.set_ylim(0, 110)
    ax.set_ylabel("tasks passing all acceptance tests (%)")
    ax.grid(axis="y", color=GRID)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(frameon=False, loc="upper left")
    _title(
        fig,
        f"Same {len(meta.get('tasks', []))} tasks, same tests: {model} on a laptop CPU",
        f"{meta.get('repeats', 1)} repeat(s), temperature {meta['model'].get('temperature', 0)}. Held-out workflows never see acceptance-test failures.",
    )
    out = ASSETS / "workflow_results.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    outs.append(out)

    cats = sorted(
        {c for k in keys for c in wfs[k]["attempt_failures"]},
        key=lambda c: -sum(wfs[k]["attempt_failures"].get(c, 0) for k in keys),
    )
    if cats:
        palette = [BLUE, ORANGE, "#7b61c9", "#1a9e9e", "#b5651d", GREY, "#c0458a", "#4d7c0f", CRITICAL, INK2]
        fig = plt.figure(figsize=(11, 4.8))
        ax = fig.add_axes([0.2, 0.14, 0.56, 0.66])
        lefts = [0] * len(keys)
        for i, c in enumerate(cats[:10]):
            vals = [wfs[k]["attempt_failures"].get(c, 0) for k in keys]
            ax.barh(
                range(len(keys)),
                vals,
                left=lefts,
                color=palette[i],
                label=c.replace("_", " "),
                edgecolor=BG,
                linewidth=2,
            )
            lefts = [a + b for a, b in zip(lefts, vals, strict=True)]
        ax.set_yticks(range(len(keys)), [WORKFLOW_NAMES.get(k, k) for k in keys])
        ax.invert_yaxis()
        ax.set_xlabel("failed attempts")
        ax.legend(frameon=False, bbox_to_anchor=(1.01, 1), loc="upper left", fontsize=9.5)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        _title(fig, "Why attempts failed", "Category of every failed attempt, repairs included.")
        out = ASSETS / "failure_categories.png"
        fig.savefig(out, dpi=160)
        plt.close(fig)
        outs.append(out)
    return outs


def repair_outcomes(run_dir: Path) -> Path:
    """What each repair actually did: resent the same code, or changed it for better, same or worse."""
    import sys

    sys.path.insert(0, str(ROOT / "src"))
    from tdd_agent.bench import load_records
    from tdd_agent.report import WORKFLOW_NAMES

    kinds = [
        "identical code resent",
        "changed, fewer tests passing",
        "changed, no change in tests",
        "changed, more tests passing",
    ]
    colors = [GREY, CRITICAL, "#c9a227", GOOD]
    counts = {"B": [0, 0, 0, 0], "C": [0, 0, 0, 0]}
    for r in load_records(run_dir):
        if r["workflow"] not in counts or r.get("feedback_mode") != "acceptance":
            continue
        atts = r["attempts"]
        for prev, cur in zip(atts, atts[1:], strict=False):  # consecutive pairs
            passed = lambda a: a["acceptance"]["passed"] if a.get("acceptance") else 0  # noqa: E731
            if cur["code"] == prev["code"]:
                k = 0
            elif passed(cur) < passed(prev):
                k = 1
            elif passed(cur) == passed(prev):
                k = 2
            else:
                k = 3
            counts[r["workflow"]][k] += 1
    fig = plt.figure(figsize=(11, 3.9))
    ax = fig.add_axes([0.2, 0.2, 0.55, 0.52])
    for row, wf in enumerate(["B", "C"]):
        left = 0
        total = sum(counts[wf])
        for k, value in enumerate(counts[wf]):
            if value:
                ax.barh(row, value, left=left, color=colors[k], edgecolor=BG, linewidth=2)
                if value / total > 0.06:
                    ax.text(
                        left + value / 2, row, str(value), ha="center", va="center", color="white", fontweight="bold"
                    )
            left += value
    ax.set_yticks([0, 1], [WORKFLOW_NAMES["B"], WORKFLOW_NAMES["C"]])
    ax.invert_yaxis()
    ax.set_xlabel("repair attempts")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in colors]
    ax.legend(handles, kinds, frameon=False, bbox_to_anchor=(1.01, 1), loc="upper left", fontsize=9.5)
    all_repairs = sum(sum(v) for v in counts.values())
    same = counts["B"][0] + counts["C"][0]
    _title(
        fig,
        "What the repairs actually did",
        f"{same} of {all_repairs} repair attempts sent back byte-identical code, despite feedback quoting the failed requirement.",
    )
    out = ASSETS / "repair_outcomes.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", help="a real-model run folder to chart")
    args = parser.parse_args()
    ASSETS.mkdir(exist_ok=True)
    made = [security_matrix(), mutation_kill()]
    if args.run:
        made += workflow_results(Path(args.run))
        made.append(repair_outcomes(Path(args.run)))
    for path in made:
        print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
