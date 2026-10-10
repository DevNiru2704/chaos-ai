"""Render the baseline result figures from baseline/results/baseline_run_<dataset>.json.

Follows feasibility/make_figures.py: matplotlib, reads results JSON, writes PNGs named
fig_<name>.png. Output goes to baseline/figures/. Run from anywhere:

    python -m baseline.make_figures
"""

import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import roc_auc_score, roc_curve

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(HERE, "results")
OUT = os.path.join(HERE, "figures")

DATASETS = [("trivia_qa", "TriviaQA"), ("nq_open", "NQ-Open")]

INK = "#14202e"
MUTED = "#5b6b7d"
ACCENT = "#1f5f8b"
WARN = "#b4531f"
GOOD = "#2b7a5e"
GRID = "#dfe5ec"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9,
    "axes.edgecolor": MUTED, "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.spines.top": False, "axes.spines.right": False,
    "figure.dpi": 200, "savefig.dpi": 200,
})

# (record key, legend label, colour, line style). Cluster count is a simple reference score.
# SelfCheckGPT NLI is a probability-like consistency score (Manakul et al., EMNLP 2023), not an
# entropy, so it only appears in the ROC comparison, not the entropy-distribution histograms.
SCORES = [
    ("semantic_entropy", "Semantic entropy", ACCENT, "-"),
    ("naive_predictive_entropy", "Naive entropy", WARN, "-"),
    ("num_clusters", "Cluster count", MUTED, ":"),
    ("selfcheckgpt_nli_score", "SelfCheckGPT NLI", GOOD, "--"),
]


def load_results() -> list[tuple[str, list[dict]]]:
    loaded = []
    for key, label in DATASETS:
        path = os.path.join(RESULTS_DIR, f"baseline_run_{key}.json")
        if not os.path.exists(path):
            print(f"skipping {label}: {path} not found")
            continue
        with open(path) as f:
            loaded.append((label, json.load(f)["records"]))
    if not loaded:
        raise SystemExit("no result files found, run python -m baseline.evaluate first")
    return loaded


def save(fig, name: str) -> None:
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {path}")


def fig_entropy_distributions(data) -> None:
    """Histograms of each entropy score, split by whether the top answer was correct."""
    fig, axes = plt.subplots(
        len(data), 2, figsize=(6.6, 2.4 * len(data)), squeeze=False
    )
    for row, (label, records) in enumerate(data):
        for col, (key, title, _, _) in enumerate(SCORES[:2]):
            ax = axes[row][col]
            ok = np.array([r[key] for r in records if r["correct"]])
            bad = np.array([r[key] for r in records if not r["correct"]])
            hi = max(ok.max(), bad.max())
            bins = np.linspace(0, hi * 1.02 if hi > 0 else 1, 16)
            ax.hist(ok, bins=bins, color=GOOD, alpha=.55, label=f"correct (n={len(ok)})")
            ax.hist(bad, bins=bins, color=WARN, alpha=.55, label=f"wrong (n={len(bad)})")
            ax.axvline(ok.mean(), color=GOOD, ls="--", lw=1)
            ax.axvline(bad.mean(), color=WARN, ls="--", lw=1)
            ax.set_title(f"{label}: {title.lower()}", fontsize=9, loc="left")
            ax.set_xlabel("entropy (nats)" if row == len(data) - 1 else "")
            ax.set_ylabel("questions" if col == 0 else "")
            ax.grid(axis="y", color=GRID, lw=.6)
            ax.set_axisbelow(True)
            if col == 1:
                ax.legend(frameon=False, fontsize=7.5, loc="upper right")
    fig.tight_layout()
    save(fig, "fig_entropy_distributions.png")


def fig_roc_curves(data) -> None:
    """ROC curves for detecting wrong answers, one panel per dataset."""
    fig, axes = plt.subplots(1, len(data), figsize=(3.3 * len(data), 3.2), squeeze=False)
    for ax, (label, records) in zip(axes[0], data):
        labels = [0 if r["correct"] else 1 for r in records]  # 1 = wrong answer
        for key, name, colour, style in SCORES:
            scores = [r[key] for r in records]
            fpr, tpr, _ = roc_curve(labels, scores)
            auc = roc_auc_score(labels, scores)
            ax.plot(fpr, tpr, color=colour, ls=style, lw=1.6 if style == "-" else 1.2,
                    label=f"{name} ({auc:.2f})")
        ax.plot([0, 1], [0, 1], color=GRID, lw=1, zorder=0)
        ax.set_title(label, fontsize=9, loc="left")
        ax.set_xlabel("false positive rate")
        ax.set_ylabel("true positive rate")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1.02)
        ax.set_aspect("equal", adjustable="box")
        ax.grid(color=GRID, lw=.6)
        ax.set_axisbelow(True)
        ax.legend(frameon=False, fontsize=7.5, loc="lower right", title="AUROC",
                  title_fontsize=7.5)
    fig.tight_layout()
    save(fig, "fig_roc_curves.png")


def main() -> None:
    data = load_results()
    fig_entropy_distributions(data)
    fig_roc_curves(data)


if __name__ == "__main__":
    main()
