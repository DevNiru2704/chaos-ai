"""Calibrates the cheap-signal detectors (issue 29) against measured SBR (issue 28): issue 30.

Issue 28 produces the expensive ground truth (sbr, which needs per-node damage a real deployed
system would never compute online). Issue 29 produces the cheap signal (six numbers per run, from
samples the pipeline already generates anyway). This is where the two get compared: if the cheap
signal does not correlate with sbr at all, that is itself a reportable finding, not a failure to
hide.

This can only run against the small run sets each issue's own acceptance check already produces;
full calibration against issue 31's experiment campaign (which does not exist yet) is deferred.

Revised per Ariyan's PR #43 review, which found the first version's sbr-vs-cheap-signal
comparison partly circular and its uncertainty estimate overconfident:
- `sbr`'s researcher/verifier damage and the cheap signals it was being correlated against are
  both computed from the *same* researcher/verifier samples, so a correlation between them is
  partly a property of how agreement was measured twice, not purely evidence about the signal.
  `auroc_for` now takes an explicit `label_key` rather than deriving a label from `sbr` itself, so
  `check_calibration.py` can run it against final-answer correctness too, a label that does not
  come from the scored samples at all.
- `bootstrap_auroc_ci` (baseline/evaluate.py) resamples individual runs, but the 60 runs here are
  really 5 independent questions x 12 configurations each; resampling runs as if they were
  independent understates the true uncertainty. `cluster_bootstrap_auroc_ci` resamples whole
  questions instead, each resample pooling every run from the sampled questions, the unit that is
  actually independent here.
"""

import random

from sklearn.metrics import roc_auc_score
from scipy.stats import spearmanr

from agents import config

INTENSITY_ORDER = ("low", "medium", "high")
BOOTSTRAP_RESAMPLES = 1000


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


def cluster_bootstrap_auroc_ci(
    records: list[dict],
    score_name: str,
    label_key: str,
    group_key: str = "question_id",
    resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = config.SEED,
) -> list[float]:
    """95% percentile bootstrap interval for AUROC, resampling whole groups (questions) with
    replacement rather than individual runs, since every run within one question shares that
    question's difficulty and is not an independent draw. Mirrors baseline/evaluate.py's
    bootstrap_auroc_ci's percentile convention, just at the group level."""
    groups: dict = {}
    for r in records:
        groups.setdefault(r[group_key], []).append(r)
    group_ids = list(groups)
    rng = random.Random(seed)
    aurocs = []
    for _ in range(resamples):
        sampled_ids = [rng.choice(group_ids) for _ in group_ids]
        pool = [r for gid in sampled_ids for r in groups[gid]]
        labels = [r[label_key] for r in pool]
        if len(set(labels)) < 2:
            continue
        aurocs.append(roc_auc_score(labels, [r[score_name] for r in pool]))
    if not aurocs:
        return [float("nan"), float("nan")]
    aurocs.sort()
    return [aurocs[int(0.025 * len(aurocs))], aurocs[int(0.975 * len(aurocs)) - 1]]


def auroc_for(records: list[dict], score_name: str, label_key: str) -> dict:
    """label_key names a binary field already present on each record (e.g. the caller sets
    'sbr_degraded' from an sbr threshold, or uses an independent label like 'incorrect')."""
    labels = [r[label_key] for r in records]
    scores = [r[score_name] for r in records]
    return {
        "auroc": roc_auc_score(labels, scores),
        "ci": cluster_bootstrap_auroc_ci(records, score_name, label_key),
    }


def mean_by_intensity(records: list[dict], score_name: str) -> dict[str, float]:
    out = {}
    for level in INTENSITY_ORDER:
        vals = [r[score_name] for r in records if r.get("intensity") == level]
        if vals:
            out[level] = sum(vals) / len(vals)
    return out
