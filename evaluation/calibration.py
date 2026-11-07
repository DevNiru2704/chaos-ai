"""Calibrates the cheap-signal detectors (issue 29) against measured SBR (issue 28): issue 30.

Issue 28 produces the expensive ground truth (sbr, which needs per-node damage a real deployed
system would never compute online). Issue 29 produces the cheap signal (six numbers per run, from
samples the pipeline already generates anyway). This is where the two get compared: if the cheap
signal does not correlate with sbr at all, that is itself a reportable finding, not a failure to
hide.

Reuses baseline/evaluate.py's bootstrap_auroc_ci rather than rewriting bootstrap resampling.

This can only run against the small run sets each issue's own acceptance check already produces;
full calibration against issue 10's experiment campaign (which does not exist yet) is deferred.
"""

from sklearn.metrics import roc_auc_score

from baseline.evaluate import bootstrap_auroc_ci
from scipy.stats import spearmanr

INTENSITY_ORDER = ("low", "medium", "high")


def spearman_correlations(
    records: list[dict], score_names: list[str]
) -> dict[str, tuple[float, float]]:
    """{score_name: (rho, pvalue)} against each record's 'sbr'."""
    sbr = [r["sbr"] for r in records]
    return {name: spearmanr([r[name] for r in records], sbr) for name in score_names}


def derive_threshold(records: list[dict]) -> float:
    """Median sbr across faulted runs, a starting cutoff per issue 30, not a final answer."""
    faulted = sorted(r["sbr"] for r in records if r.get("fault_type") != "clean")
    n = len(faulted)
    if n == 0:
        return 0.0
    mid = n // 2
    return faulted[mid] if n % 2 else (faulted[mid - 1] + faulted[mid]) / 2


def auroc_for(records: list[dict], score_name: str, threshold: float) -> dict:
    labels = [int(r["sbr"] > threshold) for r in records]
    scores = [r[score_name] for r in records]
    return {"auroc": roc_auc_score(labels, scores), "ci": bootstrap_auroc_ci(labels, scores)}


def mean_by_intensity(records: list[dict], score_name: str) -> dict[str, float]:
    out = {}
    for level in INTENSITY_ORDER:
        vals = [r[score_name] for r in records if r.get("intensity") == level]
        if vals:
            out[level] = sum(vals) / len(vals)
    return out
