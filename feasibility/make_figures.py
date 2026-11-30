"""Render the feasibility figures used in the Project Ananke proposal PDF."""
import json
import csv
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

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

res = json.load(open("feasibility_results.json"))
rows = list(csv.DictReader(open("feasibility_runs.csv")))
faulted = [r for r in rows if r["fault_type"] != "none"]
BQ = res["baseline_quality_mean"]

OUT = "../figures/"

# --- F1: latency overlap, the silent-failure regime --------------------------
fig, ax = plt.subplots(figsize=(6.6, 2.5))
lat_bad = np.array([float(r["total_latency_ms"]) for r in rows if r["degraded"] == "1"])
lat_ok = np.array([float(r["total_latency_ms"]) for r in rows if r["degraded"] == "0"])
bins = np.linspace(min(lat_ok.min(), lat_bad.min()), max(lat_ok.max(), lat_bad.max()), 55)
ax.hist(lat_ok, bins=bins, color=GOOD, alpha=.55, label="answer correct")
ax.hist(lat_bad, bins=bins, color=WARN, alpha=.55, label="answer degraded")
thr = lat_ok.mean() + 3 * lat_ok.std()
ax.axvline(thr, color=INK, ls="--", lw=1.1)
ax.annotate("typical infrastructure alarm\nthreshold (mean + 3 sd)",
            xy=(thr, ax.get_ylim()[1] * .72), xytext=(thr + 180, ax.get_ylim()[1] * .62),
            fontsize=7.5, color=INK,
            arrowprops=dict(arrowstyle="-", color=INK, lw=.8))
ax.set_xlabel("end-to-end request latency (ms)")
ax.set_ylabel("runs")
ax.legend(frameon=False, fontsize=8, loc="upper right")
ax.grid(axis="y", color=GRID, lw=.6)
ax.set_axisbelow(True)
fig.tight_layout()
fig.savefig(OUT + "fig_silent_failures.png", bbox_inches="tight")
plt.close(fig)

# --- F2: SBR vs final-answer degradation -------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.7),
                         gridspec_kw={"width_ratios": [1.35, 1]})
ax = axes[0]
colmap = {"low": "#9dc3d9", "medium": ACCENT, "high": "#0f3a56"}
for lvl in ("low", "medium", "high"):
    sub = [r for r in faulted if r["intensity"] == lvl]
    ax.scatter([float(r["sbr"]) for r in sub],
               [BQ - float(r["answer_quality"]) for r in sub],
               s=5, alpha=.45, color=colmap[lvl], label=f"{lvl} intensity",
               edgecolors="none")
x = np.array([float(r["sbr"]) for r in faulted])
y = np.array([BQ - float(r["answer_quality"]) for r in faulted])
m, b = np.polyfit(x, y, 1)
xs = np.linspace(x.min(), x.max(), 50)
ax.plot(xs, m * xs + b, color=WARN, lw=1.4)
ax.text(.03, .93, f"Spearman rho = {res['spearman_sbr_vs_quality_drop']:.3f}",
        transform=ax.transAxes, fontsize=8, color=WARN, fontweight="bold")
ax.set_xlabel("Semantic Blast Radius (proposed metric)")
ax.set_ylabel("final-answer degradation")
ax.legend(frameon=False, fontsize=7, loc="lower right", markerscale=2)
ax.grid(color=GRID, lw=.6)
ax.set_axisbelow(True)

ax = axes[1]
depths = sorted({int(r["propagation_depth"]) for r in faulted})
data = [[BQ - float(r["answer_quality"]) for r in faulted
         if int(r["propagation_depth"]) == d] for d in depths]
bp = ax.boxplot(data, labels=[str(d) for d in depths], widths=.6,
                patch_artist=True, medianprops=dict(color=WARN, lw=1.2),
                flierprops=dict(marker=".", markersize=2, alpha=.3))
for p in bp["boxes"]:
    p.set(facecolor="#e5edf4", edgecolor=MUTED, lw=.8)
ax.text(.04, .04, f"Spearman rho = {res['spearman_depth_vs_quality_drop']:.3f}",
        transform=ax.transAxes, fontsize=8, color=MUTED, fontweight="bold")
ax.set_xlabel("propagation depth (hops) alone")
ax.set_ylabel("final-answer degradation")
ax.grid(axis="y", color=GRID, lw=.6)
ax.set_axisbelow(True)
fig.tight_layout()
fig.savefig(OUT + "fig_sbr_correlation.png", bbox_inches="tight")
plt.close(fig)

# --- F3: detector AUC by feature set -----------------------------------------
fig, ax = plt.subplots(figsize=(6.6, 2.6))
fsets = ["infra only", "semantic proxies only", "infra + semantic",
         "infra + semantic + graph"]
models = ["LogisticRegression", "RandomForest", "GradientBoosting"]
cols = [ACCENT, "#7fa8c4", "#0f3a56"]
w = .26
xpos = np.arange(len(fsets))
for i, mo in enumerate(models):
    means = [res["auc"][f"{f} | {mo}"][0] for f in fsets]
    errs = [res["auc"][f"{f} | {mo}"][1] for f in fsets]
    ax.bar(xpos + (i - 1) * w, means, w, yerr=errs, capsize=2.5,
           color=cols[i], label=mo, error_kw=dict(lw=.8, ecolor=MUTED))
ax.axhline(.5, color=WARN, ls="--", lw=1)
ax.text(-.44, .513, "chance", fontsize=7.5, color=WARN)
ax.set_xticks(xpos)
ax.set_xticklabels(fsets, fontsize=8)
ax.set_ylim(.4, 1.13)
ax.set_yticks([.4,.5,.6,.7,.8,.9,1.0])
ax.set_ylabel("5-fold CV ROC-AUC")
ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper center",
          bbox_to_anchor=(.5, 1.02))
ax.grid(axis="y", color=GRID, lw=.6)
ax.set_axisbelow(True)
fig.tight_layout()
fig.savefig(OUT + "fig_detector_auc.png", bbox_inches="tight")
plt.close(fig)

# --- F4: scheduler discovery curve -------------------------------------------
fig, ax = plt.subplots(figsize=(6.6, 2.5))
cr = np.array(res["scheduler"]["curve_random"])
cu = np.array(res["scheduler"]["curve_ucb1"])
t = np.arange(1, len(cr) + 1)
ax.plot(t, cr, color=MUTED, lw=1.6, label="random selection")
ax.plot(t, cu, color=ACCENT, lw=1.6, label="UCB1 bandit selection")
ax.axhline(9, color=GRID, lw=1)
ax.annotate("", xy=(36.1, 9), xytext=(56.0, 9),
            arrowprops=dict(arrowstyle="<->", color=WARN, lw=1))
ax.text(46, 8.35, "20 fewer experiments\nto saturation", fontsize=7.5,
        color=WARN, ha="center")
ax.set_xlabel("experiments executed")
ax.set_ylabel("distinct failure modes found")
ax.set_ylim(0, 9.9)
ax.legend(frameon=False, fontsize=8, loc="lower right")
ax.grid(color=GRID, lw=.6)
ax.set_axisbelow(True)
fig.tight_layout()
fig.savefig(OUT + "fig_scheduler.png", bbox_inches="tight")
plt.close(fig)

print("figures written to", OUT)
