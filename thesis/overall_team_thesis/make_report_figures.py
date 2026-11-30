"""Render the report's data figures at print resolution (300 dpi) into thesis/overall_team_thesis/figures/.

Phase A figures reuse baseline/make_figures.py unchanged (same plots, same colours), only saved
at a higher resolution and into the report folder. Phase B figures are drawn from the saved
results in evaluation/results/ and baseline/results/; no number is typed in here. The pipeline
and SBR diagrams are TikZ in thesis/overall_team_thesis/figures/*.tex, not produced by this script.

Run from the repo root: python thesis/overall_team_thesis/make_report_figures.py
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from baseline import make_figures as mf
from chaos.injector import FAULT_TARGETS, INTENSITIES
from evaluation.sbr import semantic_blast_radius
from evaluation.check_damage import _FAULT_NODE

OUT = os.path.join(HERE, "figures")
RESULTS = os.path.join(ROOT, "evaluation", "results")
LAMBDA = 0.35  # the campaign's selected decay rate (campaign_summary.json lambda_fit)
FAULT_LABELS = {
    "stale_vector_index": "stale vector index",
    "embedding_drift": "embedding drift",
    "reranker_degradation": "reranker degradation",
    "partial_memory_write": "partial memory write",
}


def _json(*parts):
    with open(os.path.join(*parts)) as f:
        return json.load(f)


def _save(fig, name):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {path}")


def phase_a():
    mf.OUT = OUT
    plt.rcParams["savefig.dpi"] = 300
    data = mf.load_results()
    mf.fig_entropy_distributions(data)
    mf.fig_roc_curves(data)


def phase_b_sbr_by_intensity():
    runs = [json.loads(line) for line in open(os.path.join(RESULTS, "campaign_runs.jsonl"))]
    faulted = [r for r in runs if r["kind"] == "faulted"]
    for r in faulted:
        r["sbr"] = semantic_blast_radius(r["damages"], _FAULT_NODE[r["fault_type"]], LAMBDA)["sbr"]
    fig, ax = plt.subplots(figsize=(4.6, 3.2))
    x = np.arange(len(INTENSITIES))
    for fault in FAULT_TARGETS:
        ys = [np.mean([r["sbr"] for r in faulted if r["fault_type"] == fault and r["intensity"] == i])
              for i in INTENSITIES]
        ax.plot(x, ys, marker="o", lw=1.2, ms=4, label=FAULT_LABELS[fault])
    overall = [np.mean([r["sbr"] for r in faulted if r["intensity"] == i]) for i in INTENSITIES]
    ax.plot(x, overall, color=mf.INK, lw=2.4, marker="s", ms=5, label="all faults")
    ax.set_xticks(x, INTENSITIES)
    ax.set_xlabel("fault intensity")
    ax.set_ylabel(f"mean SBR ($\\lambda$ = {LAMBDA})")
    ax.grid(color=mf.GRID, lw=.6)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=7.5)
    fig.tight_layout()
    _save(fig, "phase_b_sbr_by_intensity.png")


def phase_b_auroc():
    cal = _json(RESULTS, "calibration_check_campaign.json")
    rows = []
    for key, label in (("trivia_qa", "Phase A, TriviaQA, wrong answer"),
                       ("nq_open", "Phase A, NQ-Open, wrong answer")):
        s = _json(ROOT, "baseline", "results", f"baseline_run_{key}.json")["summary"]
        rows.append((label, s["semantic_entropy_auroc"], s["auroc_95ci"]["semantic_entropy"], mf.ACCENT))
    for key, label in (("sbr_auroc", "Phase B, SBR above median"),
                       ("correctness_auroc", "Phase B, final answer wrong"),
                       ("fault_induced_auroc", "Phase B, fault-induced error")):
        rows.append((label, cal[key]["auroc"], cal[key]["ci"], mf.WARN))
    fig, ax = plt.subplots(figsize=(6.0, 2.9))
    y = np.arange(len(rows))[::-1]
    for yi, (label, auc, ci, colour) in zip(y, rows):
        ax.errorbar(auc, yi, xerr=[[auc - ci[0]], [ci[1] - auc]], fmt="o", color=colour,
                    capsize=3, lw=1.4, ms=5)
        ax.text(ci[1] + 0.012, yi, f"{auc:.3f}", va="center", fontsize=7.5, color=mf.INK)
    ax.axvline(0.5, color=mf.MUTED, lw=1, ls=":")
    ax.set_yticks(y, [r[0] for r in rows])
    ax.set_xlim(0.4, 0.95)
    ax.set_xlabel("AUROC (95% confidence interval)")
    ax.grid(axis="x", color=mf.GRID, lw=.6)
    ax.set_axisbelow(True)
    fig.tight_layout()
    _save(fig, "phase_b_auroc.png")


def phase_b_silent():
    sf = _json(RESULTS, "campaign_summary.json")["silent_failure"]
    groups = [("degraded", "degraded\nfaulted runs"), ("fault_induced", "fault-induced\nerrors"),
              ("all_faulted", "all faulted\nruns"), ("clean", "clean runs\n(reference)")]
    fig, ax = plt.subplots(figsize=(4.8, 3.0))
    for i, (key, label) in enumerate(groups):
        g = sf[key]
        ax.bar(i, 100 * g["silent_fraction"], color=mf.GOOD if key == "clean" else mf.ACCENT,
               width=.62)
        ax.text(i, 100 * g["silent_fraction"] + 1.5, f"{g['silent_runs']}/{g['runs']}",
                ha="center", fontsize=7.5, color=mf.INK)
    ax.set_xticks(range(len(groups)), [g[1] for g in groups], fontsize=7.5)
    ax.set_ylabel("runs that look silent (%)")
    ax.set_ylim(0, 70)
    ax.grid(axis="y", color=mf.GRID, lw=.6)
    ax.set_axisbelow(True)
    fig.tight_layout()
    _save(fig, "phase_b_silent_failures.png")


def phase_b_scatter():
    cal = _json(RESULTS, "calibration_check_campaign.json")
    best = cal["best_score"]
    rho = cal["correlations"][best][0]
    rng = np.random.default_rng(0)  # jitter on y only (the signal value, sd 0.01), so the many exact zeros stay visible
    colours = {"low": mf.GOOD, "medium": mf.ACCENT, "high": mf.WARN}
    fig, ax = plt.subplots(figsize=(4.6, 3.3))
    for level in INTENSITIES:
        pts = [r for r in cal["records"] if r["intensity"] == level]
        ax.scatter([r["sbr"] for r in pts], [r[best] + rng.normal(0, .01) for r in pts],
                   s=7, alpha=.35, color=colours[level], label=level, linewidths=0)
    ax.set_xlabel(f"SBR ($\\lambda$ = {LAMBDA})")
    ax.set_ylabel(best.replace("_", " "))
    ax.text(.03, .95, f"Spearman $\\rho$ = {rho:+.3f}", transform=ax.transAxes, va="top",
            fontsize=8)
    ax.grid(color=mf.GRID, lw=.6)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=7.5, title="intensity", title_fontsize=7.5,
              markerscale=3, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=3)
    fig.tight_layout()
    _save(fig, "phase_b_cheap_signal_vs_sbr.png")


if __name__ == "__main__":
    phase_a()
    phase_b_sbr_by_intensity()
    phase_b_auroc()
    phase_b_silent()
    phase_b_scatter()
