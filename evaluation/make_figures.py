"""Draw every chart and diagram used in the report.

    python evaluation/make_figures.py

Charts are drawn from ``evaluation/results/results.json`` (written by
run_evaluation.py); diagrams are generated from the OWL file itself, so a
figure can never disagree with the artefact it describes.  Output: docs/figures.

Colour: one validated colour-blind-safe palette is used throughout.  Blue is
always the system as delivered; orange is the fixed-sequence baseline.
"""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evaluation"))

import plan_data as plan  # noqa: E402
from jouletutor.ontology_service import OntologyService  # noqa: E402

OUT = ROOT / "docs" / "figures"
RES = json.loads((ROOT / "evaluation" / "results" / "results.json").read_text())
BEFORE = json.loads(
    (ROOT / "evaluation" / "results" / "chat_before_guard_extension.json").read_text()
)

# ---- palette (validated with the data-visualisation checker: CVD-safe in this order) ----------
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN = (
    "#2a78d6",
    "#eb6834",
    "#1baf7a",
    "#eda100",
    "#e87ba4",
    "#008300",
)
RAMP = ["#86b6ef", "#2a78d6", "#0d366b"]  # ordinal: strong -> average -> struggling
INK, INK2, MUTED, GRID, AXIS, WASH = (
    "#0b0b0b",
    "#52514e",
    "#898781",
    "#e1e0d9",
    "#c3c2b7",
    "#eef3fb",
)
STATUS = {"Low": "#d9f0d9", "Medium": "#fdecc0", "High": "#f9d9cb", "Very high": "#f0c2c2"}
PROFILES = ["strong", "average", "struggling"]
NAMES = {"strong": "Strong", "average": "Average", "struggling": "Struggling"}

family = (
    "Inter" if any(f.name == "Inter" for f in font_manager.fontManager.ttflist) else "DejaVu Sans"
)
plt.rcParams.update(
    {
        "font.family": family,
        "font.size": 9,
        "text.color": INK,
        "axes.labelcolor": INK2,
        "axes.edgecolor": AXIS,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.labelcolor": INK2,
        "ytick.labelcolor": INK2,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "axes.axisbelow": True,
        "axes.titlesize": 10,
        "axes.titleweight": "semibold",
        "axes.titlelocation": "left",
        "legend.frameon": False,
        "figure.dpi": 100,
        "savefig.dpi": 200,
        "savefig.facecolor": "white",
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.linewidth": 0.8,
    }
)


def save(fig, name: str) -> None:
    fig.savefig(OUT / f"{name}.png", bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    print("  wrote", name + ".png")


def bars(
    ax,
    groups,
    series,
    values,
    errors=None,
    colors=None,
    fmt="{:.1f}",
    width=0.22,
    label_pad=0.0,
    gap=0.05,
    size=7.0,
):
    """Grouped thin bars with a surface gap, optional 95 % CI whiskers and a value label on every cap."""
    n = len(series)
    for j, name in enumerate(series):
        xs = [i + (j - (n - 1) / 2) * (width + gap) for i in range(len(groups))]
        ys = [values[g][name] for g in groups]
        ax.bar(
            xs,
            ys,
            width=width,
            color=colors[j],
            edgecolor="white",
            linewidth=1.2,
            label=name,
            zorder=3,
        )
        top = ys
        if errors:
            err = [
                [y - errors[g][name][0] for g, y in zip(groups, ys)],
                [errors[g][name][1] - y for g, y in zip(groups, ys)],
            ]
            ax.errorbar(
                xs, ys, yerr=err, fmt="none", ecolor=INK2, elinewidth=0.9, capsize=2, zorder=4
            )
            top = [errors[g][name][1] for g in groups]
        for x, y, t in zip(xs, ys, top):
            ax.text(
                x, t + label_pad, fmt.format(y), ha="center", va="bottom", fontsize=size, color=INK2
            )
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels([NAMES.get(g, g) for g in groups])
    ax.tick_params(axis="x", length=0)


# ================================================================== charts from the evaluation
def policy_comparison():
    table = RES["simulation"]["table"]
    series = {
        "Fixed sequence": "fixed",
        "Adaptive, same number of items": "adaptive_capped",
        "Adaptive, to mastery": "adaptive",
    }
    colors = [ORANGE, AQUA, BLUE]
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.3), gridspec_kw={"wspace": 0.28})
    for ax, measure, title, fmt, pad in (
        (axes[0], "true_known_end", "Concepts truly known at the end (of 13)", "{:.1f}", 0.15),
        (axes[1], "items", "Assessed items attempted", "{:.0f}", 2.0),
    ):
        values = {p: {s: table[p][k][measure]["mean"] for s, k in series.items()} for p in PROFILES}
        errors = {
            p: {
                s: (table[p][k][measure]["ci_low"], table[p][k][measure]["ci_high"])
                for s, k in series.items()
            }
            for p in PROFILES
        }
        bars(ax, PROFILES, list(series), values, errors, colors, fmt, label_pad=pad)
        ax.set_title(title)
        ax.set_xlabel("Simulated learner profile")
    axes[0].set_ylim(0, 14.8)
    axes[0].set_yticks(range(0, 14, 2))
    axes[1].set_ylim(0, 165)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        loc="upper center",
        ncol=3,
        bbox_to_anchor=(0.5, 1.07),
        handlelength=1.2,
        columnspacing=1.8,
    )
    save(fig, "chart_policy_comparison")


def ablation():
    table = RES["simulation"]["table"]
    series = {
        "Full policy": "adaptive",
        "Without remediation": "no_remediation",
        "Without prerequisite review": "no_review",
        "Mastery gating only": "mastery_only",
    }
    colors = [BLUE, MAGENTA, GREEN, YELLOW]
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.3), gridspec_kw={"wspace": 0.22})
    for ax, measure, title, fmt, pad in (
        (axes[0], "items", "Assessed items attempted", "{:.0f}", 2.0),
        (axes[1], "misconceptions_end", "Misconceptions still held at the end", "{:.2f}", 0.02),
    ):
        values = {p: {s: table[p][k][measure]["mean"] for s, k in series.items()} for p in PROFILES}
        errors = {
            p: {
                s: (table[p][k][measure]["ci_low"], table[p][k][measure]["ci_high"])
                for s, k in series.items()
            }
            for p in PROFILES
        }
        bars(
            ax,
            PROFILES,
            list(series),
            values,
            errors,
            colors,
            fmt,
            width=0.17,
            label_pad=pad,
            gap=0.055,
            size=6.6,
        )
        ax.set_title(title)
        ax.set_xlabel("Simulated learner profile")
    axes[0].set_ylim(0, 168)
    axes[1].set_ylim(0, 1.15)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        loc="upper center",
        ncol=4,
        bbox_to_anchor=(0.5, 1.07),
        handlelength=1.2,
        columnspacing=1.4,
    )
    save(fig, "chart_ablation")


def threshold_tradeoff():
    sweep = RES["simulation"]["threshold_sweep"]
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.2), gridspec_kw={"wspace": 0.3})
    for ax, key, title, scale in (
        (axes[0], "items", "Assessed items needed to finish (mean)", 1),
        (
            axes[1],
            "learners_with_false_mastery",
            "Learners with a falsely mastered concept (%)",
            100,
        ),
    ):
        for color, profile in zip(RAMP, PROFILES):
            rows = [w for w in sweep if w["profile"] == profile]
            xs = [w["threshold"] for w in rows]
            ys = [(w[key]["mean"] if isinstance(w[key], dict) else w[key]) * scale for w in rows]
            ax.plot(
                xs,
                ys,
                color=color,
                linewidth=2,
                marker="o",
                markersize=7,
                markeredgecolor="white",
                markeredgewidth=1.6,
                label=NAMES[profile],
                zorder=3,
                clip_on=False,
            )
        ax.axvline(0.95, color=AXIS, linewidth=0.8, zorder=1)
        ax.set_title(title)
        ax.set_xlabel("Mastery threshold on P(known)")
        ax.set_xticks([0.80, 0.85, 0.90, 0.95, 0.98])
        ax.set_xlim(0.785, 0.995)
        ax.set_ylim(bottom=0)
    axes[0].annotate(
        "value used",
        (0.95, axes[0].get_ylim()[1] * 0.04),
        xytext=(-4, 0),
        textcoords="offset points",
        ha="right",
        fontsize=7.5,
        color=MUTED,
    )
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        loc="upper center",
        ncol=3,
        bbox_to_anchor=(0.5, 1.07),
        handlelength=1.6,
        columnspacing=1.8,
    )
    save(fig, "chart_threshold_tradeoff")


def calibration():
    cal = RES["simulation"]["calibration"]
    fig, axes = plt.subplots(1, 4, figsize=(7.4, 2.5), sharey=True, gridspec_kw={"wspace": 0.2})
    for ax, key, title in zip(
        axes, ["all", *PROFILES], ["All learners", "Strong", "Average", "Struggling"]
    ):
        bins = [
            b for b in cal[key]["bins"] if b["n"] >= 50
        ]  # ignore bins too sparse to estimate a rate
        ax.plot([0, 1], [0, 1], color=AXIS, linewidth=1, zorder=1)
        ax.plot(
            [b["predicted"] for b in bins],
            [b["observed"] for b in bins],
            color=BLUE,
            linewidth=2,
            marker="o",
            markersize=6,
            markeredgecolor="white",
            markeredgewidth=1.4,
            zorder=3,
        )
        ax.set_title(title)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_aspect("equal")
        ax.set_xticks([0, 0.5, 1])
        ax.set_yticks([0, 0.5, 1])
        ax.set_xticklabels(["0", "0.5", "1"])
        ax.set_yticklabels(["0", "0.5", "1"])
        ax.grid(True, axis="both")
        ax.text(
            0.04,
            0.96,
            f"ECE {cal[key]['ece']:.3f}\nAUC {cal[key]['auc']:.2f}",
            transform=ax.transAxes,
            va="top",
            fontsize=7.5,
            color=INK2,
        )
    axes[0].set_ylabel("Observed proportion correct")
    fig.supxlabel(
        "Probability of a correct answer predicted by the student model",
        fontsize=9,
        color=INK2,
        y=-0.06,
    )
    save(fig, "chart_calibration")


def bkt_trace(kb):
    trace = RES["simulation"]["trace"]["concepts"]
    fig, axes = plt.subplots(
        len(trace), 1, figsize=(7.4, 4.6), sharex=True, gridspec_kw={"hspace": 0.42}
    )
    for ax, (cid, rows) in zip(axes, trace.items()):
        xs, ys = [r["item"] for r in rows], [r["estimate"] for r in rows]
        known_from = next((r["item"] for r in rows if r["known"]), None)
        if known_from is not None:
            ax.axvspan(known_from - 0.5, xs[-1] + 0.5, color=WASH, zorder=0)
            ax.text(
                known_from + 0.3,
                0.06,
                "simulated learner truly knows the concept",
                fontsize=7.5,
                color=MUTED,
            )
        ax.axhline(0.95, color=AXIS, linewidth=0.8, zorder=1)
        ax.plot(xs, ys, color=BLUE, linewidth=2, zorder=3)
        px = [r["item"] for r in rows if r["practised"] == cid]
        ax.plot(
            px,
            [r["estimate"] for r in rows if r["practised"] == cid],
            linestyle="none",
            marker="o",
            markersize=5.5,
            color=BLUE,
            markeredgecolor="white",
            markeredgewidth=1.2,
            zorder=4,
        )
        ax.set_ylim(0, 1.05)
        ax.set_yticks([0, 0.5, 0.95])
        ax.set_yticklabels(["0", "0.5", "0.95"])
        ax.set_title(kb.concepts[cid].label, fontsize=9)
        ax.set_xlim(0.5, xs[-1] + 0.5)
    axes[1].set_ylabel("Tutor's estimate of P(known)")
    axes[-1].set_xlabel("Assessed item number (dots mark items that practised the concept)")
    save(fig, "chart_bkt_trace")


def hbar(
    name, labels, values, title, xlabel, fmt, log=True, figsize=(7.4, 3.0), colors=None, note=None
):
    fig, ax = plt.subplots(figsize=(6.9, figsize[1]))
    fig.subplots_adjust(left=0.43, right=0.97)
    ys = list(range(len(labels)))[::-1]
    ax.barh(
        ys, values, height=0.52, color=colors or BLUE, edgecolor="white", linewidth=1.2, zorder=3
    )
    if log:
        ax.set_xscale("log")
        ax.set_xlim(min(values) / 3, max(values) * 12)
    else:
        ax.set_xlim(0, max(values) * 1.18)
    for y, v in zip(ys, values):
        ax.text(
            v * (1.18 if log else 1) + (0 if log else max(values) * 0.012),
            y,
            fmt(v),
            va="center",
            fontsize=8,
            color=INK2,
        )
    ax.set_yticks(ys)
    ax.set_yticklabels(labels)
    ax.tick_params(axis="y", length=0)
    ax.grid(True, axis="x")
    ax.grid(False, axis="y")
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    if note:
        fig.text(0.01, -0.04, note, fontsize=7.5, color=MUTED)
    save(fig, name)


def reasoner_ablation():
    # measurements recorded during development (see docs/measurements.md); single runs on the same machine
    labels = [
        "First version: nominal in the definition\nof EnergyQuantity (full reasoning)",
        "Nominal removed\n(full reasoning)",
        "Nominal removed\n(classification only)",
        "… and inverse-functional properties\nremoved (classification only)",
        "… and cardinality restrictions\nremoved (classification only)",
        "Class-based definition, before\nthe diagrams (full reasoning)",
        "Final version with diagrams (full\nreasoning, mean of 5 runs)",
    ]
    hbar(
        "chart_reasoner_ablation",
        labels,
        [528.6, 6.43, 5.32, 5.29, 4.32, 6.15, RES["performance"]["hermit_reasoning_s"]["mean"]],
        "HermiT reasoning time",
        "Seconds (logarithmic scale)",
        lambda v: f"{v:.1f} s" if v > 100 else f"{v:.2f} s",
        figsize=(7.4, 4.1),
    )


def performance():
    perf, ui = RES["performance"], RES["interface"]["page_rerun_ms"]
    pages = sorted(v["median"] for v in ui.values())
    rows = [
        ("Start-up with live HermiT reasoning", perf["start_with_reasoning_s"]["mean"] * 1000),
        ("Start-up from the inference cache", perf["start_from_cache_s"]["mean"] * 1000),
        ("Slowest page re-run (Progress)", pages[-1]),
        ("Typical page re-run (median page)", pages[len(pages) // 2]),
        ("Read the whole knowledge base with SPARQL", perf["knowledge_base_snapshot"]["median_ms"]),
        ("Write learner model to the ontology", perf["sync_learner_model"]["median_ms"]),
        ("Choose the next activity", perf["next_activity"]["median_ms"]),
        ("SPARQL query: concepts open to study", perf["unlock_query_sparql"]["median_ms"]),
        ("Generate a problem instance", perf["instantiate_problem"]["median_ms"]),
        ("Tutor-chat reply (offline mode)", perf["chat_reply_offline"]["median_ms"]),
        ("Check an answer and diagnose it", perf["check_answer"]["median_ms"]),
    ]
    rows.sort(key=lambda r: -r[1])
    fmt = lambda v: (
        f"{v / 1000:.2f} s"
        if v >= 1000
        else f"{v:.0f} ms" if v >= 10 else f"{v:.2f} ms" if v >= 0.1 else f"{v * 1000:.0f} µs"
    )  # noqa: E731
    hbar(
        "chart_performance",
        [r[0] for r in rows],
        [r[1] for r in rows],
        "Time per operation",
        "Milliseconds (logarithmic scale)",
        fmt,
        figsize=(7.4, 3.9),
    )


def output_guard():
    after, before = RES["chat"]["output_guard"], BEFORE["output_guard"]
    order = [
        "3 s.f. in the display unit",
        "full precision, SI unit",
        "comma thousands separators",
        "scientific notation (e)",
        "scientific notation (x 10^n)",
        "2 s.f. in the display unit",
        "spelled out digit by digit",
    ]
    names = [
        "3 significant figures",
        "Full precision, SI unit",
        "Comma thousands separators",
        "Exponent form (1.35e5)",
        "Power of ten (1.35 × 10^5)",
        "Rounded to 2 significant figures",
        "Spelled out digit by digit",
    ]
    fig, ax = plt.subplots(figsize=(6.9, 3.4))
    fig.subplots_adjust(left=0.36, right=0.98)
    ys = list(range(len(order)))[::-1]
    h = 0.3
    ax.barh(
        [y + h / 2 + 0.02 for y in ys],
        [before[k]["rate"] * 100 for k in order],
        height=h,
        color=MUTED,
        edgecolor="white",
        linewidth=1.2,
        label="First version of the guard",
        zorder=3,
    )
    ax.barh(
        [y - h / 2 - 0.02 for y in ys],
        [after[k]["rate"] * 100 for k in order],
        height=h,
        color=BLUE,
        edgecolor="white",
        linewidth=1.2,
        label="After extension",
        zorder=3,
    )
    for y, k in zip(ys, order):
        ax.text(
            before[k]["rate"] * 100 + 1.5,
            y + h / 2 + 0.02,
            f"{before[k]['rate'] * 100:.0f}%",
            va="center",
            fontsize=7.5,
            color=INK2,
        )
        ax.text(
            after[k]["rate"] * 100 + 1.5,
            y - h / 2 - 0.02,
            f"{after[k]['rate'] * 100:.0f}%",
            va="center",
            fontsize=7.5,
            color=INK2,
        )
    ax.set_yticks(ys)
    ax.set_yticklabels(names)
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, 112)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.grid(True, axis="x")
    ax.grid(False, axis="y")
    ax.set_xlabel(
        f"Simulated model replies in which the final answer was withheld (%), {after[order[0]]['replies']} replies per format"
    )
    ax.legend(
        loc="lower center", bbox_to_anchor=(0.42, 1.09), ncol=2, handlelength=1.2, columnspacing=1.8
    )
    save(fig, "chart_output_guard")


# ================================================================== project-plan charts
def gantt():
    fig = plt.figure(figsize=(7.0, 4.9))
    ax = fig.add_axes([0.43, 0.09, 0.56, 0.84])  # labels sit in the left margin, inside the figure
    n = len(plan.ACTIVITIES)
    previous = None
    for i, (wp, name, first, last) in enumerate(plan.ACTIVITIES):
        y = n - 1 - i
        continuous = "continuous" in name
        ax.barh(
            y,
            last - first + 1,
            left=first - 1,
            height=0.46,
            color=BLUE,
            alpha=0.45 if continuous else 1.0,
            edgecolor="white",
            linewidth=1.2,
            zorder=3,
        )
        ax.text(-0.15, y, name, ha="right", va="center", fontsize=8.5, color=INK)
        if wp != previous:
            ax.text(
                -0.75,
                y,
                wp,
                ha="left",
                va="center",
                fontsize=8.5,
                color=MUTED,
                fontweight="semibold",
                transform=ax.get_yaxis_transform(),
            )
            if previous is not None:
                ax.axhline(y + 0.5, color=GRID, linewidth=0.8, xmin=-0.75, clip_on=False)
            previous = wp
    ax.barh(
        -1,
        0.5,
        left=plan.WEEKS - 0.5,  # the second half of the final week
        height=0.46,
        color="white",
        edgecolor=MUTED,
        hatch="////",
        linewidth=0.8,
        zorder=3,
    )
    ax.text(-0.15, -1, "Contingency buffer", ha="right", va="center", fontsize=8, color=INK)
    for mid, week, _ in plan.MILESTONES:
        ax.plot(week, n + 0.25, marker="D", markersize=7, color=INK, zorder=5, clip_on=False)
        ax.text(
            week,
            n + 0.95,
            mid,
            ha="center",
            va="bottom",
            fontsize=8,
            color=INK,
            fontweight="semibold",
        )
        ax.axvline(week, color=GRID, linewidth=0.8, zorder=1)
    ax.set_xlim(0, plan.WEEKS)
    ax.set_ylim(-1.6, n + 0.6)
    ax.set_xticks([w - 0.5 for w in range(1, plan.WEEKS + 1)])
    ax.set_xticklabels(range(1, plan.WEEKS + 1))
    ax.set_yticks([])
    ax.tick_params(axis="x", length=0)
    ax.grid(False)
    for w in range(1, plan.WEEKS):
        ax.axvline(w, color=GRID, linewidth=0.5, zorder=0)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel(
        "Project week        ◆ milestone      lighter bars: continuous activity      hatched: buffer"
    )
    save(fig, "chart_gantt")


def risk_matrix():
    fig, ax = plt.subplots(figsize=(5.6, 4.3))
    cells: dict[tuple[int, int], list[str]] = {}
    for rid, _, likelihood, impact, _, _ in plan.RISKS:
        cells.setdefault((impact, likelihood), []).append(rid)
    for impact in range(1, 6):
        for likelihood in range(1, 6):
            score = impact * likelihood
            ax.add_patch(
                Rectangle(
                    (impact - 0.5, likelihood - 0.5),
                    1,
                    1,
                    facecolor=STATUS[plan.band(score)],
                    edgecolor="white",
                    linewidth=2,
                )
            )
            ax.text(
                impact + 0.42,
                likelihood - 0.42,
                str(score),
                ha="right",
                va="bottom",
                fontsize=7,
                color=MUTED,
            )
            ids = cells.get((impact, likelihood))
            if ids:
                ax.text(
                    impact,
                    likelihood + 0.05,
                    "\n".join(textwrap.wrap(" ".join(ids), 9)),
                    ha="center",
                    va="center",
                    fontsize=9,
                    color=INK,
                    fontweight="semibold",
                )
    ax.set_xlim(0.5, 5.5)
    ax.set_ylim(0.5, 5.5)
    ax.set_aspect("equal")
    ax.set_xticks(range(1, 6))
    ax.set_yticks(range(1, 6))
    ax.set_xticklabels(["1\nVery low", "2\nLow", "3\nMedium", "4\nHigh", "5\nVery high"])
    ax.set_yticklabels(["1 Very low", "2 Low", "3 Medium", "4 High", "5 Very high"])
    ax.set_xlabel("Impact")
    ax.set_ylabel("Likelihood")
    ax.grid(False)
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    handles = [Rectangle((0, 0), 1, 1, facecolor=STATUS[b], edgecolor="white") for b in STATUS]
    labels = ["Low (1–4)", "Medium (5–9)", "High (10–14)", "Very high (15–25)"]
    ax.legend(
        handles,
        labels,
        loc="center left",
        bbox_to_anchor=(1.03, 0.5),
        title="Risk score",
        handlelength=1.2,
        alignment="left",
    )
    save(fig, "chart_risk_matrix")


def feature_matrix():
    """Author's synthesis of the reviewed systems.  2 = reported as a core feature, 1 = partly or in a
    limited form, 0 = not reported in the cited source."""
    columns = [
        "Inspectable domain model",
        "Per-concept student model",
        "Adaptive task selection",
        "Graduated, step-level help",
        "Misconception diagnosis",
        "Free-text dialogue",
        "Open learner model",
        "Learning outcomes measured",
    ]
    rows = [
        ("Rimac (Katz et al., 2021)", [2, 2, 1, 2, 0, 1, 0, 2]),
        ("Physics Playground (Shute et al., 2021)", [2, 2, 2, 1, 0, 0, 0, 2]),
        ("NewtBot (Lieb and Goel, 2024)", [0, 0, 0, 0, 0, 2, 0, 0]),
        ("PS2 Pal (Kestin et al., 2025)", [1, 0, 0, 1, 0, 2, 0, 2]),
        ("Socratic chatbot (Hashmi and Rebello, 2025)", [0, 0, 0, 1, 0, 2, 0, 0]),
        ("JouleTutor (this project)", [2, 2, 2, 2, 2, 1, 2, 0]),
    ]
    fills, marks = {0: "white", 1: "#cde2fb", 2: "#5598e7"}, {0: "○", 1: "◐", 2: "●"}
    # Fixed row height and margins (inches), so the cells keep their shape whatever the number of rows.
    row_h, bottom, top = 0.362, 0.414, 1.288
    height = bottom + top + row_h * len(rows)
    fig = plt.figure(figsize=(7.0, height))
    ax = fig.add_axes([0.385, bottom / height, 0.50, row_h * len(rows) / height])
    for i, (name, scores) in enumerate(rows):
        y = len(rows) - 1 - i
        for j, s in enumerate(scores):
            ax.add_patch(
                Rectangle((j, y), 1, 1, facecolor=fills[s], edgecolor="white", linewidth=2)
            )
            ax.text(
                j + 0.5,
                y + 0.5,
                marks[s],
                ha="center",
                va="center",
                fontsize=11,
                color=INK,
                fontfamily="DejaVu Sans",
            )
        ax.text(
            -0.12,
            y + 0.5,
            name,
            ha="right",
            va="center",
            fontsize=8.5,
            color=INK,
            fontweight="semibold" if i == len(rows) - 1 else "normal",
        )
    ax.axhline(1, color=AXIS, linewidth=0.8, xmin=-0.8, clip_on=False)
    for j, c in enumerate(columns):
        ax.text(
            j + 0.35,
            len(rows) + 0.12,
            c,
            ha="left",
            va="bottom",
            rotation=42,
            rotation_mode="anchor",
            fontsize=8.2,
            color=INK2,
        )
    ax.set_xlim(0, len(columns))
    ax.set_ylim(0, len(rows))
    ax.axis("off")
    fig.text(
        0.02,
        0.138 / height,
        "●  reported as a core feature      ◐  partly, or in a limited form      ○  not reported in the cited source",
        fontsize=8,
        color=INK2,
        fontfamily="DejaVu Sans",
    )
    save(fig, "chart_feature_matrix")


# ================================================================== diagrams generated with Graphviz / Mermaid
FONT = "Inter" if family == "Inter" else "Helvetica"
TINT = {"DomainEntity": "#e3eefc", "PedagogicalEntity": "#fde8de", "LearnerEntity": "#dcf3ea"}


def dot(name: str, source: str, engine: str = "dot") -> None:
    (OUT / "src").mkdir(exist_ok=True)
    (OUT / "src" / f"{name}.dot").write_text(source)
    subprocess.run(
        [
            engine,
            "-Tpng",
            "-Gdpi=200",
            "-o",
            str(OUT / f"{name}.png"),
            str(OUT / "src" / f"{name}.dot"),
        ],
        check=True,
    )
    from PIL import Image

    width, height = Image.open(OUT / f"{name}.png").size
    print(f"  wrote {name}.png  ({width / 200:.1f} x {height / 200:.1f} in at full size)")


def class_hierarchy(kb):
    from owlready2 import Thing

    lines = [
        f'digraph G {{ rankdir=LR; nodesep=0.045; ranksep=0.42; node [shape=box, style="rounded,filled", fontname="{FONT}", '
        f'fontsize=10.5, height=0.23, margin="0.08,0.02", color="{AXIS}", fillcolor=white]; edge [color="{MUTED}", arrowsize=0.6, arrowhead=empty];'
    ]

    def walk(cls, tint):
        defined = bool(cls.equivalent_to)
        label = ("≡ " if defined else "") + cls.name
        lines.append(
            f'"{cls.name}" [label="{label}", fillcolor="{tint}"{", peripheries=2, color=\"" + BLUE + "\"" if defined else ""}];'
        )
        for sub in sorted(cls.subclasses(), key=lambda c: c.name):
            lines.append(f'"{cls.name}" -> "{sub.name}" [dir=back];')
            walk(sub, tint)

    for top in sorted(Thing.subclasses(world=kb.world), key=lambda c: c.name):
        if top.namespace.base_iri == kb.ns.base_iri:
            walk(top, TINT.get(top.name, "white"))
    lines.append("}")
    dot("diagram_class_hierarchy", "\n".join(lines))


# Every arrow in the two property diagrams: (source class, target class, property, functional, inverse-functional).
# The diagrams are a curated summary, so each arrow is checked against the ontology before anything is drawn.
PROPERTY_ARROWS = [
    ("KnowledgeComponent", "Topic", "belongsToTopic", True, False),
    ("KnowledgeComponent", "KnowledgeComponent", "hasDirectPrerequisite", False, False),
    ("KnowledgeComponent", "KnowledgeComponent", "hasPrerequisite", False, False),
    ("KnowledgeComponent", "Formula", "hasFormula", False, False),
    ("KnowledgeComponent", "Formula", "hasKeyFormula", True, False),
    ("KnowledgeComponent", "LearningResource", "hasLearningResource", False, False),
    ("Formula", "PhysicalQuantity", "definesQuantity", True, False),
    ("Formula", "PhysicalQuantity", "involvesQuantity", False, False),
    ("PhysicalQuantity", "Unit", "hasSIUnit", True, False),
    ("PhysicalQuantity", "ScaledUnit", "hasAlternativeUnit", False, False),
    ("PhysicalQuantity", "PhysicalQuantity", "isCommonlyConfusedWith", False, False),
    ("ScaledUnit", "Unit", "isScaledFormOf", True, False),
    ("Misconception", "KnowledgeComponent", "concernsConcept", False, False),
    ("MasteryState", "Learner", "ofLearner", True, False),
    ("MasteryState", "KnowledgeComponent", "aboutConcept", True, False),
    ("Misconception", "KnowledgeComponent", "mayAffectConcept", False, False),
    ("Learner", "KnowledgeComponent", "hasMastered", False, False),
    ("NumericProblem", "KnowledgeComponent", "assessesConcept", False, False),
    ("ConceptualQuestion", "KnowledgeComponent", "assessesConcept", False, False),
    ("NumericProblem", "Formula", "requiresFormula", False, False),
    ("NumericProblem", "Formula", "hasPrincipalFormula", True, False),
    ("NumericProblem", "PhysicalQuantity", "hasTargetQuantity", True, False),
    ("NumericProblem", "SpecificMalRule", "hasMalRule", False, False),
    ("SpecificMalRule", "Misconception", "evidencesMisconception", True, False),
    ("ConceptualQuestion", "AnswerOption", "hasAnswerOption", False, True),
    ("AnswerOption", "Misconception", "evidencesMisconception", True, False),
    ("NumericProblem", "ProblemParameter", "hasParameter", False, True),
    ("ProblemParameter", "PhysicalQuantity", "representsQuantity", True, False),
    ("NumericProblem", "Hint", "hasHint", False, True),
    ("NumericProblem", "SolutionStep", "hasSolutionStep", False, True),
    ("NumericProblem", "KnowledgeComponent", "presupposesConcept", False, False),
    ("NumericProblem", "Misconception", "canDiagnose", False, False),
    ("ConceptualQuestion", "Misconception", "canDiagnose", False, False),
    ("NumericProblem", "PhysicalQuantity", "usesQuantity", False, False),
    ("NumericProblem", "Diagram", "hasDiagram", True, True),
    ("FreeBodyDiagram", "ForceArrow", "showsForce", False, True),
    ("Diagram", "DiagramLabel", "hasDiagramLabel", False, True),
    ("Diagram", "DiagramLayout", "hasLayout", True, False),
]


def check_property_arrows(kb) -> None:
    """Refuse to draw unless every arrow matches a declared domain, range and characteristic in the ontology,
    and every sub-property, property chain and rule named in the labels is declared as drawn."""
    from owlready2 import (AsymmetricProperty, FunctionalProperty, InverseFunctionalProperty,
                           IrreflexiveProperty, Or, TransitiveProperty)

    def entity(name):
        found = kb.world[kb.ns.base_iri + name]
        assert found is not None, f"{name} is not declared in the ontology"
        return found

    def within(cls, declared):  # cls is, or is a subclass of, the declared class (or one member of a union)
        return any(m in cls.ancestors() for m in (declared.Classes if isinstance(declared, Or) else [declared]))

    for source, target, name, functional, inverse_functional in PROPERTY_ARROWS:
        prop, s, t = entity(name), entity(source), entity(target)
        assert not prop.domain or any(within(s, d) for d in prop.domain), f"{name}: {source} is outside its domain"
        assert not prop.range or any(within(t, r) for r in prop.range), f"{name}: {target} is outside its range"
        assert (FunctionalProperty in prop.is_a) == functional, f"{name}: functional differs from the drawing"
        assert (InverseFunctionalProperty in prop.is_a) == inverse_functional, f"{name}: inverse-functional differs"
    assert TransitiveProperty in entity("hasPrerequisite").is_a
    assert {AsymmetricProperty, IrreflexiveProperty, entity("hasPrerequisite")} <= set(entity("hasDirectPrerequisite").is_a)
    assert entity("hasFormula") in entity("hasKeyFormula").is_a
    assert entity("requiresFormula") in entity("hasPrincipalFormula").is_a
    chains = lambda n: sorted([q.name for q in c.properties] for c in entity(n).property_chain)  # noqa: E731
    assert chains("presupposesConcept") == [["assessesConcept", "hasPrerequisite"]]
    assert chains("usesQuantity") == [["requiresFormula", "involvesQuantity"]]
    assert chains("canDiagnose") == [["hasAnswerOption", "evidencesMisconception"], ["hasMalRule", "evidencesMisconception"]]
    heads = [str(r).split("->")[1].strip() for r in kb.world.rules()]
    assert any(h.startswith("hasMastered(") for h in heads) and any(h.startswith("mayAffectConcept(") for h in heads)
    print(f"  checked {len(PROPERTY_ARROWS)} property arrows against the ontology")


def property_graph(kb):
    """Two diagrams (the domain model, and the pedagogical model that hangs off it) so that each stays legible."""
    check_property_arrows(kb)
    d, p, l = TINT["DomainEntity"], TINT["PedagogicalEntity"], TINT["LearnerEntity"]
    head = (
        f'digraph G {{ rankdir=TB; nodesep=0.5; ranksep=0.62; node [shape=box, style="rounded,filled", fontname="{FONT}", fontsize=11, '
        f'margin="0.11,0.06", color="{AXIS}"]; edge [fontname="{FONT}", fontsize=9, color="{INK2}", fontcolor="{INK2}", arrowsize=0.7];'
    )
    node = lambda n, tint: f'"{n}" [fillcolor="{tint}"];'  # noqa: E731
    edge = lambda a, b, t: f'"{a}" -> "{b}" [label="{t}"];'  # noqa: E731
    inferred = (
        lambda a, b, t: f'"{a}" -> "{b}" [label="{t}", style=dashed, color="{ORANGE}", fontcolor="#a3401a"];'
    )  # noqa: E731

    domain = [head] + [
        node(n, d)
        for n in (
            "Topic",
            "KnowledgeComponent",
            "Formula",
            "PhysicalQuantity",
            "Unit",
            "ScaledUnit",
            "Misconception",
        )
    ]
    domain += [node("LearningResource", p), node("Learner", l), node("MasteryState", l)]
    domain += [
        edge("KnowledgeComponent", "Topic", "belongsToTopic (F)"),
        edge(
            "KnowledgeComponent",
            "KnowledgeComponent",
            "hasDirectPrerequisite (asym., irrefl.)\n⊑ hasPrerequisite (transitive)",
        ),
        edge("KnowledgeComponent", "Formula", "hasFormula\n⊒ hasKeyFormula (F)"),
        edge("KnowledgeComponent", "LearningResource", "hasLearningResource"),
        edge("Formula", "PhysicalQuantity", "definesQuantity (F)\ninvolvesQuantity"),
        edge("PhysicalQuantity", "Unit", "hasSIUnit (F)"),
        edge("PhysicalQuantity", "ScaledUnit", "hasAlternativeUnit"),
        edge("PhysicalQuantity", "PhysicalQuantity", "isCommonlyConfusedWith"),
        edge("ScaledUnit", "Unit", "isScaledFormOf (F)"),
        edge("Misconception", "KnowledgeComponent", "concernsConcept"),
        edge("MasteryState", "Learner", "ofLearner (F)"),
        edge("MasteryState", "KnowledgeComponent", "aboutConcept (F)"),
        inferred("Misconception", "KnowledgeComponent", "mayAffectConcept\n(SWRL rule R2)"),
        inferred("Learner", "KnowledgeComponent", "hasMastered\n(SWRL rule R1)"),
        "}",
    ]
    dot("diagram_properties_domain", "\n".join(domain))

    head = head.replace(
        "rankdir=TB; nodesep=0.5; ranksep=0.62", "rankdir=LR; nodesep=0.16; ranksep=0.3"
    )
    pedagogy = [head] + [
        node(n, p)
        for n in (
            "NumericProblem",
            "ConceptualQuestion",
            "AnswerOption",
            "SpecificMalRule",
            "ProblemParameter",
            "Hint",
            "SolutionStep",
        )
    ]
    pedagogy += [
        node(n, d) for n in ("KnowledgeComponent", "Formula", "PhysicalQuantity", "Misconception")
    ]
    pedagogy += [
        edge("NumericProblem", "KnowledgeComponent", "assessesConcept"),
        edge("ConceptualQuestion", "KnowledgeComponent", "assessesConcept"),
        edge("NumericProblem", "Formula", "requiresFormula ⊒\nhasPrincipalFormula (F)"),
        edge("NumericProblem", "PhysicalQuantity", "hasTarget\nQuantity (F)"),
        edge("NumericProblem", "SpecificMalRule", "hasMalRule"),
        edge("SpecificMalRule", "Misconception", "evidences\nMisconception (F)"),
        edge("ConceptualQuestion", "AnswerOption", "hasAnswer\nOption (IF)"),
        edge("AnswerOption", "Misconception", "evidences\nMisconception (F)"),
        edge("NumericProblem", "ProblemParameter", "hasParameter\n(IF)"),
        edge("ProblemParameter", "PhysicalQuantity", "represents\nQuantity (F)"),
        edge("NumericProblem", "Hint", "hasHint (IF)"),
        edge("NumericProblem", "SolutionStep", "hasSolution\nStep (IF)"),
        inferred("NumericProblem", "KnowledgeComponent", "presupposes\nConcept (chain)"),
        inferred("NumericProblem", "Misconception", "canDiagnose\n(chain)"),
        inferred("ConceptualQuestion", "Misconception", "canDiagnose\n(chain)"),
        inferred("NumericProblem", "PhysicalQuantity", "usesQuantity\n(chain)"),
        "}",
    ]
    dot("diagram_properties_pedagogy", "\n".join(pedagogy))


def diagram_model(kb):
    """The part of the tutoring model that describes free-body diagrams and sketches (arrows checked above)."""
    check_property_arrows(kb)
    p = TINT["PedagogicalEntity"]

    def data(cls: str) -> list[str]:  # the data properties whose domain is cls, or a union that contains it
        names = lambda c: [x.name for x in c.Classes] if hasattr(c, "Classes") else [c.name]  # noqa: E731
        return sorted(
            prop.name
            for prop in kb.world.data_properties()
            if any(cls in names(c) for c in prop.domain)
        )

    record = lambda cls: f'"{cls}" [shape=record, label="{{{cls}|{"\\l".join(data(cls))}\\l}}"];'  # noqa: E731
    sub = 'dir=back, arrowtail=empty, color="#8a93a3"'
    kinds = sorted(c.name for c in kb.ns.ForceArrow.subclasses())
    special = {c.name: f" (⊒ {', '.join(s.name for s in c.subclasses())})" for c in kb.ns.ForceArrow.subclasses() if list(c.subclasses())}
    kind_text = "\\l".join(k + special.get(k, "") for k in kinds)
    lines = [
        f'digraph G {{ rankdir=TB; nodesep=0.3; ranksep=0.42; node [shape=box, style="rounded,filled", fontname="{FONT}", '
        f'fontsize=10.5, margin="0.09,0.04", color="{AXIS}", fillcolor="{p}"]; '
        f'edge [fontname="{FONT}", fontsize=9, color="{INK2}", fontcolor="{INK2}", arrowsize=0.7];',
        '"NumericProblem";',
        record("Diagram"),
        record("ForceArrow"),
        record("DiagramLabel"),
        '"DiagramLayout"; "FreeBodyDiagram"; "SituationSketch";',
        f'"kinds" [label="{len(kinds)} disjoint subclasses:\\l{kind_text}\\l", fontsize=9.5];',
        '"NumericProblem" -> "Diagram" [label=" hasDiagram (F, IF)"];',
        '"FreeBodyDiagram" -> "ForceArrow" [label=" showsForce (IF)"];',
        '"Diagram" -> "DiagramLabel" [label=" hasDiagramLabel (IF)"];',
        '"Diagram" -> "DiagramLayout" [label=" hasLayout (F)"];',
        f'"Diagram" -> "FreeBodyDiagram" [{sub}]; "Diagram" -> "SituationSketch" [{sub}];',
        f'"ForceArrow" -> "kinds" [{sub}];',
        '{ rank=same; "FreeBodyDiagram"; "SituationSketch"; "DiagramLabel"; "DiagramLayout"; }',
    ]
    for cls, text in (("FrictionProblem", "≡ NumericProblem ⊓\\n∃hasDiagram.(∃showsForce.FrictionArrow)"),
                      ("InclinedPlaneProblem", "≡ NumericProblem ⊓\\n∃hasDiagram.(∃hasSurfaceAngleExpression.string)")):
        assert kb.ns[cls].equivalent_to, cls
        lines.append(f'"{cls}" [label="{cls}\\n{text}", peripheries=2, color="{BLUE}", fontsize=9.5];')
        lines.append(f'"NumericProblem" -> "{cls}" [{sub}];')
    lines.append('{ rank=same; "Diagram"; "FrictionProblem"; "InclinedPlaneProblem"; }')
    lines.append("}")
    dot("diagram_model", "\n".join(lines))


def diagram_gallery(kb):
    """Four diagrams exactly as the renderer draws them in the browser, for fixed problem instances."""
    from playwright.sync_api import sync_playwright

    from jouletutor.problem_engine import ProblemEngine

    engine = ProblemEngine(kb)
    cells = []
    for letter, (iid, seed) in zip("abcd", (("WCF_3", 4), ("WAF_3", 2), ("COE_2", 3), ("PWR_2", 5))):
        inst = engine.instantiate(kb.numeric_items[iid], seed)
        drawing = engine.diagram(inst)
        cells.append(
            f"<figure><div class='d'>{drawing.svg}</div><figcaption>({letter}) {iid}: {inst.stem}</figcaption></figure>"
        )
    page = (
        "<html><head><meta charset='utf-8'><style>body{margin:0;background:#fff;font-family:'Source Sans 3',Arial,sans-serif}"
        ".g{display:grid;grid-template-columns:560px 560px;gap:18px 28px;padding:18px}figure{margin:0}"
        ".d{height:400px;display:flex;align-items:center;justify-content:center}"
        "figcaption{font-size:14px;color:#334155;line-height:1.35;margin-top:6px}</style></head><body><div class='g'>"
        + "".join(cells)
        + "</div></body></html>"
    )
    src = OUT / "src" / "diagram_gallery.html"
    src.parent.mkdir(exist_ok=True)
    src.write_text(page, encoding="utf-8")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        tab = browser.new_page(viewport={"width": 1190, "height": 600}, device_scale_factor=2)
        tab.goto(src.resolve().as_uri())
        tab.wait_for_timeout(300)
        tab.locator(".g").screenshot(path=str(OUT / "diagram_gallery.png"))
        browser.close()
    print("  wrote diagram_gallery.png")


def prerequisite_graph(kb):
    """Asserted prerequisite links (solid) and, for ONE concept, the links the reasoner adds by transitivity (dashed)."""
    example = "KC_ConservationOfMechanicalEnergy"
    topics = {
        t[0]: (t[1], tint)
        for t, tint in zip(kb.topics, ["#e3eefc", "#fde8de", "#dcf3ea", "#fdf0cf"])
    }
    key = "".join(
        f'<td bgcolor="{tint}" border="1" color="{AXIS}" cellpadding="5">{label}</td><td width="8"></td>'
        for label, tint in topics.values()
    )
    lines = [
        f'digraph G {{ rankdir=LR; nodesep=0.16; ranksep=0.34; fontname="{FONT}"; fontsize=10; labelloc=b; '
        f'label=<<table border="0" cellborder="0" cellspacing="0"><tr><td>Topic:  </td>{key}'
        f"<td>   dashed outline: extension concept</td></tr></table>>; "
        f'node [shape=box, style="rounded,filled", fontname="{FONT}", fontsize=10.5, margin="0.1,0.06", color="{AXIS}"]; '
        f'edge [arrowsize=0.7, color="{INK2}"];'
    ]
    for cid, c in kb.concepts.items():
        label = "\\n".join(textwrap.wrap(f"{c.seq}. {c.label}", 15))
        style = "rounded,filled" + (",dashed" if c.tier == "extension" else "")
        lines.append(
            f'"{cid}" [label="{label}", fillcolor="{topics[c.topic][1]}", style="{style}"];'
        )
    for cid, c in kb.concepts.items():
        for pre in c.direct_prereqs:
            lines.append(f'"{pre}" -> "{cid}";')
    for pre in sorted(set(kb.concepts[example].all_prereqs) - set(kb.concepts[example].direct_prereqs)):  # repeatable
        lines.append(
            f'"{pre}" -> "{example}" [style=dashed, color="{ORANGE}", constraint=false, arrowsize=0.6];'
        )
    lines.append("}")
    dot("diagram_prerequisites", "\n".join(lines))


def architecture():
    box = lambda n, label, tint="white": f'{n} [label=<{label}>, fillcolor="{tint}"];'  # noqa: E731
    t = (
        lambda title, sub: f'<b>{title}</b><br/><font point-size="9" color="{INK2}">{sub}</font>'
    )  # noqa: E731
    src = f"""digraph G {{ rankdir=TB; nodesep=0.22; ranksep=0.4; compound=true; fontname="{FONT}";
      node [shape=box, style="rounded,filled", fontname="{FONT}", fontsize=11, margin="0.1,0.07", color="{AXIS}"];
      edge [fontname="{FONT}", fontsize=9, color="{INK2}", fontcolor="{INK2}", arrowsize=0.7];
      learner [label="Learner (web browser)", shape=box, style="rounded", color="{MUTED}"];
      subgraph cluster_ui {{ label="Interface model"; labeljust=l; fontsize=9.5; fontcolor="{MUTED}"; color="{GRID}"; style=rounded;
        {box("ui", t("Streamlit application (app.py)", "My pathway · Learn · Practise · Progress<br/>Ask the tutor · Ontology explorer · About and privacy"), "#e3eefc")} }}
      subgraph cluster_tutor {{ label="Tutoring layer (package jouletutor)"; labeljust=l; fontsize=9.5; fontcolor="{MUTED}"; color="{GRID}"; style=rounded;
        {box("policy", t("Tutoring policy", "tutor_policy.py<br/>pedagogical model:<br/>what next, and why"), "#fde8de")}
        {box("engine", t("Problem engine", "problem_engine.py, safe_eval.py<br/>generation, checking,<br/>mal-rule diagnosis, hints"), "#fde8de")}
        {box("chat", t("Tutor chat", "genai_tutor.py<br/>retrieval, guards,<br/>offline tutor or LLM"), "#fde8de")}
        {box("student", t("Student model", "student_model.py<br/>Bayesian knowledge<br/>tracing"), "#dcf3ea")} }}
      subgraph cluster_kb {{ label="Knowledge layer"; labeljust=l; fontsize=9.5; fontcolor="{MUTED}"; color="{GRID}"; style=rounded;
        {box("service", t("Ontology service (ontology_service.py)", "Owlready2 · SPARQL · HermiT · inference cache"), "#e3eefc")} }}
      owl [label=<<b>jouletutor.owl</b><br/><font point-size="9" color="{INK2}">domain and pedagogical<br/>knowledge (OWL 2 DL)</font>>, shape=cylinder, style=filled, fillcolor="#e3eefc"];
      cache [label=<<b>Inference cache</b><br/><font point-size="9" color="{INK2}">materialised inferences<br/>+ SHA-256 digest</font>>, shape=cylinder, style=filled, fillcolor=white];
      db [label=<<b>SQLite</b><br/><font point-size="9" color="{INK2}">attempts, mastery,<br/>misconception events</font>>, shape=cylinder, style=filled, fillcolor="#dcf3ea"];
      llm [label=<<b>Language model</b><br/><font point-size="9" color="{INK2}">optional, external API</font>>, style="rounded,dashed", color="{MUTED}"];
      learner -> ui [dir=both, label="  HTTPS / WebSocket"];
      ui -> policy; ui -> engine; ui -> student; ui -> chat;
      policy -> service [label=" concepts open\\l to study (SPARQL)\\l"]; engine -> service; chat -> service [label=" facts"];
      student -> service [label=" mastery states"]; student -> db;
      service -> owl [label=" load"]; service -> cache [dir=both, label=" read / refresh"]; chat -> llm [style=dashed, label=" prompt without\\l the answer\\l"];
      {{rank=same; owl; cache; llm; db;}}
    }}"""
    dot("diagram_architecture", src)


def deployment():
    t = (
        lambda title, sub: f'<<b>{title}</b><br/><font point-size="9" color="{INK2}">{sub}</font>>'
    )  # noqa: E731
    src = f"""digraph G {{ rankdir=TB; nodesep=0.45; ranksep=0.42; fontname="{FONT}";
      node [shape=box, style="rounded,filled", fillcolor=white, fontname="{FONT}", fontsize=11, margin="0.13,0.08", color="{AXIS}"];
      edge [fontname="{FONT}", fontsize=9, color="{INK2}", fontcolor="{INK2}", arrowsize=0.7];
      browser [label={t("Learner's browser", "no installation; no learner data stored locally")}];
      proxy [label={t("Reverse proxy (planned)", "TLS termination, rate limiting")}, style="rounded,filled,dotted", color="{MUTED}"];
      subgraph cluster_c {{ label="Container, non-root user"; labeljust=l; fontsize=9.5; fontcolor="{MUTED}"; color="{GRID}"; style=rounded;
        app [label={t("Streamlit server process", "one shared read-only knowledge base;<br/>learner state held per session")}, fillcolor="#e3eefc"];
        cache [label={t("Ontology and inference cache", "baked into the image at build time")}, shape=cylinder];
      }}
      build [label={t("Build stage", "HermiT (Java) reasons once;<br/>planned: the test suite and the<br/>OWL API check gate the build")}, fillcolor="#fde8de"];
      volume [label={t("Data volume", "SQLite file:<br/>pseudonymous learner records")}, shape=cylinder, fillcolor="#dcf3ea"];
      llm [label={t("Language-model provider", "optional; API key held in<br/>an environment variable")}, style="rounded,dashed", color="{MUTED}"];
      browser -> proxy [label="  HTTPS", dir=both]; proxy -> app [label="  HTTP / WebSocket", dir=both];
      app -> cache [label="  load at start"]; build -> cache [label="  writes"];
      app -> volume [label="  SQL with bound parameters", dir=both];
      app -> llm [style=dashed, label="  HTTPS: question and ontology facts,\\l  never the answer\\l"];
      {{rank=same; app; cache;}} {{rank=same; volume; llm;}}
    }}"""
    dot("diagram_deployment", src)


def sequence():
    src = """%%{init: {"theme": "base", "sequence": {"actorMargin": 34, "messageMargin": 26, "boxMargin": 6, "noteMargin": 24, "width": 118, "height": 44},
      "themeVariables": {"fontFamily": "Inter, Helvetica, Arial", "fontSize": "17px", "primaryColor": "#e3eefc",
      "primaryBorderColor": "#c3c2b7", "primaryTextColor": "#0b0b0b", "lineColor": "#52514e", "signalColor": "#52514e",
      "signalTextColor": "#0b0b0b", "noteBkgColor": "#fde8de", "noteBorderColor": "#c3c2b7", "actorLineColor": "#c3c2b7"}}}%%
sequenceDiagram
    autonumber
    actor L as Learner
    participant UI as Interface
    participant PE as Problem<br/>engine
    participant SM as Student<br/>model
    participant TP as Tutoring<br/>policy
    participant OS as Ontology<br/>service
    participant DB as SQLite
    L->>UI: answer and unit
    UI->>PE: check(value, unit)
    PE->>OS: units, mal-rules, tolerances
    Note over PE: compares the answer with<br/>the mal-rule values that<br/>safe_eval computed when<br/>the problem was made
    PE-->>UI: result, diagnosis
    UI->>SM: record_outcome(unaided?)
    Note over SM: knowledge-tracing<br/>update
    UI->>DB: log attempt and misconception
    UI->>TP: next_activity(state)
    TP->>OS: sync, then query
    Note over OS: rule R1, then SPARQL<br/>FILTER NOT EXISTS
    OS-->>TP: concepts open to study
    TP-->>UI: activity, reason, evidence
    UI-->>L: feedback, next step
"""
    (OUT / "src").mkdir(exist_ok=True)
    path = OUT / "src" / "diagram_sequence.mmd"
    path.write_text(src)
    subprocess.run(
        [
            "mmdc",
            "-i",
            str(path),
            "-o",
            str(OUT / "diagram_sequence.png"),
            "-s",
            "2.2",
            "-b",
            "white",
            "-w",
            "1000",
            "-q",
        ],
        check=True,
    )
    from PIL import Image

    width, height = Image.open(OUT / "diagram_sequence.png").size
    print(f"  wrote diagram_sequence.png  ({width} x {height} px)")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    kb = OntologyService()
    for draw in (
        policy_comparison,
        ablation,
        threshold_tradeoff,
        calibration,
        reasoner_ablation,
        performance,
        output_guard,
        gantt,
        risk_matrix,
        feature_matrix,
        architecture,
        deployment,
        sequence,
    ):
        draw()
    for draw in (bkt_trace, class_hierarchy, prerequisite_graph, property_graph, diagram_model, diagram_gallery):
        draw(kb)


if __name__ == "__main__":
    main()
