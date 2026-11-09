"""Acceptance check for issue 30: a short, honest written summary of how well the cheap-signal
detectors (issue 29) track measured SBR (issue 28), on the run sets each of those issues' own
acceptance checks already produce.

Issue 31's experiment campaign now exists (evaluation/campaign.py, 1170 real runs in
evaluation/results/campaign_runs.jsonl). `--campaign` reruns this same analysis against that real
data instead of generating a fresh 5-question check: `_report` (the correlation table, best-score
pick, the three AUROCs, monotonicity, discrimination) is shared unchanged between both, since it
only depends on the record shape, not on how the records were collected. The one check that
cannot be shared as-is is stability, since the live check reruns one fixed config three times
live, while the campaign already has three repeats of all 360 configs recorded; see
`_campaign_stability`. `--campaign` also reports the same correlation/AUROC/monotonicity numbers
a second time on repeat-averaged records (`_average_over_repeats`), to see whether the per-run
noise `_campaign_stability` finds changes that picture once it is averaged away.

Reuses check_sbr.py's 5-question x 4-fault x 3-intensity sweep and reseeding, adding score_run's
six cheap-signal numbers per run plus 3 reseeded repeats of one fixed configuration for the
stability check.

Revised per Ariyan's PR #43 review:
- Every record now also carries final-answer correctness (`baseline.dataset.is_correct`), a label
  that does not come from the researcher/verifier samples the cheap signals score, unlike sbr's
  own researcher/verifier damage. The best-correlating score's AUROC is reported against both
  labels, not just sbr, so a reader can see whether the sbr-based reading survives an
  independent check.
- AUROC confidence intervals use evaluation.calibration's cluster_bootstrap_auroc_ci (resamples
  whole questions), not a resample of the 60 runs as if they were independent draws.
- The discrimination comparison now also reports each group's spread and a Mann-Whitney U
  p-value instead of asserting the difference in means is "meaningful" on 5 runs each.
- The stability comparison is now against the variance across that same question's other 11
  configurations, not pooled across all 5 questions, so question-to-question difficulty is not
  mixed into "variance across configurations."
- Results are saved to evaluation/results/calibration_check.json, following
  baseline/evaluate.py's own save convention, so this run does not need to be repeated to see
  the numbers again.

Revised again per Ariyan's re-review (non-blocking; wording and one small addition, not new
experiments per his own comment):
- Raw final-answer incorrectness is mostly question difficulty (whatever fault is injected, a
  small model gets some questions wrong regardless). Each record now also carries
  `fault_induced_error`: correct on the clean run of the same question but incorrect under the
  fault. This isolates damage the fault actually caused from baseline question difficulty, and is
  reported as a third, more targeted independent AUROC check.
- The best score's rho is negative, so its AUROC below 0.5 is a flipped signal, not a weak one;
  printed explicitly now instead of being left for a reader to work out, and monotonicity is
  checked in whichever direction the correlation's sign implies (decreasing counts as monotonic
  when rho < 0).
- Stability (n=3 repeats) and the cluster-bootstrapped CIs (5 questions, few distinct resamples)
  are both printed with an explicit small-sample caveat instead of being called conclusive.

The best-correlating score is still picked by |rho| on this same run set (an in-sample choice);
with only 5 questions available before issue 31's campaign exists, there isn't a larger held-out
set to pick it on instead. Flagged here rather than hidden.

Run from the repo root:
    python -m evaluation.check_calibration             # live 5-question check
    python -m evaluation.check_calibration --campaign  # analysis against the real campaign
"""

import argparse
import json
import math
import os
import statistics
import zlib

from scipy.stats import mannwhitneyu

from agents import config
from agents.check_pipeline import first_supporting_sentence
from agents.dataset import load_questions
from agents.pipeline import MemoryStore
from agents.retrieval import RetrievalIndex
from baseline.dataset import is_correct
from baseline.entailment import EntailmentModel
from baseline.model_client import ModelClient
from chaos.injector import FAULT_TARGETS, INTENSITIES, FaultSpec
from evaluation.calibration import (
    auroc_for,
    derive_threshold,
    mean_by_intensity,
    spearman_correlations,
)
from evaluation.check_damage import _FAULT_NODE, _reseed
from evaluation.check_sbr import PROVISIONAL_LAM
from evaluation.cheap_signal import score_run
from evaluation.damage import node_damage
from evaluation.sbr import semantic_blast_radius
from telemetry.trace import NODES, run_traced

NUM_CHECKED = 5
SCORE_NAMES = [
    f"{node}_{metric}"
    for node in ("researcher", "verifier")
    for metric in ("semantic_entropy", "naive_entropy", "selfcheckgpt_nli")
]
STABILITY_REPEATS = 3
# Fixed configuration for the stability check: same question, fault, and intensity each repeat.
STABILITY_FAULT, STABILITY_INTENSITY = "embedding_drift", "high"

CAMPAIGN_RUNS_PATH = os.path.join(config.RESULTS_DIR, "campaign_runs.jsonl")
CAMPAIGN_SUMMARY_PATH = os.path.join(config.RESULTS_DIR, "campaign_summary.json")
CAMPAIGN_OUTPUT_PATH = os.path.join(config.RESULTS_DIR, "calibration_check_campaign.json")


def _record(
    ex, fault_type, intensity, clean_run, clean_trace, faulted_trace, faulted_run,
    entailment_model,
):
    damages = {
        n: node_damage(
            n, clean_trace.nodes[n].output, faulted_trace.nodes[n].output, entailment_model
        )
        for n in NODES
    }
    sbr = semantic_blast_radius(damages, _FAULT_NODE[fault_type], lam=PROVISIONAL_LAM)["sbr"]
    scores = score_run(faulted_run, entailment_model)
    flat = {f"{node}_{metric}": v for node, s in scores.items() for metric, v in s.items()}
    correct = is_correct(faulted_run.final_answer, [ex.answer])
    clean_correct = is_correct(clean_run.final_answer, [ex.answer])
    return {
        "question_id": ex.id,
        "fault_type": fault_type,
        "intensity": intensity,
        "sbr": sbr,
        "correct": correct,
        "incorrect": int(not correct),
        # Isolates damage the fault actually caused from baseline question difficulty (point 2,
        # Ariyan's re-review): raw incorrectness also fires on questions the model gets wrong
        # regardless of the fault.
        "fault_induced_error": int(clean_correct and not correct),
        **flat,
    }


def _load_campaign_records() -> tuple[list[dict], dict]:
    """Reshapes issue 31's real faulted runs into this module's record shape. Reuses the lambda
    already fit and reviewed in campaign_summary.json rather than refitting it a second time;
    every other field this module needs is already on each faulted campaign record except sbr
    itself, which campaign.py stores as per-node damages instead so lambda could be refit without
    rerunning anything. Also returns that lambda fit's own rho_by_lambda, so main_campaign can
    flag how little it actually constrains lambda (per Ariyan's PR #45 review)."""
    with open(CAMPAIGN_SUMMARY_PATH) as f:
        lambda_fit = json.load(f)["lambda_fit"]
    lam = lambda_fit["best_lambda"]

    records = []
    with open(CAMPAIGN_RUNS_PATH) as f:
        for line in f:
            r = json.loads(line)
            if r["kind"] != "faulted":
                continue
            sbr = semantic_blast_radius(r["damages"], _FAULT_NODE[r["fault_type"]], lam=lam)["sbr"]
            records.append({
                "question_id": r["question_id"],
                "repeat": r["repeat"],
                "fault_type": r["fault_type"],
                "intensity": r["intensity"],
                "sbr": sbr,
                "correct": r["correct"],
                "incorrect": int(not r["correct"]),
                "fault_induced_error": int(r["clean_correct"] and not r["correct"]),
                **{s: r[s] for s in SCORE_NAMES},
            })
    assert len(records) == 1080, f"expected 1080 faulted campaign runs, got {len(records)}"
    return records, lambda_fit


def _campaign_stability(records: list[dict], score_name: str) -> dict:
    """Generalizes the live check's single-config stability check to the whole campaign: every
    one of the 360 (question, fault_type, intensity) configs already has 3 repeats recorded, so
    the within-config-vs-across-config variance comparison can be averaged over all of them
    instead of one hand-picked question and config."""
    configs: dict[tuple, list[float]] = {}
    for r in records:
        configs.setdefault((r["question_id"], r["fault_type"], r["intensity"]), []).append(
            r[score_name]
        )
    within = [statistics.pvariance(v) for v in configs.values() if len(v) > 1]

    by_question: dict[str, list[float]] = {}
    for (qid, _, _), vals in configs.items():
        by_question.setdefault(qid, []).append(statistics.mean(vals))
    across = [statistics.pvariance(v) for v in by_question.values() if len(v) > 1]

    mean_within, mean_across = statistics.mean(within), statistics.mean(across)
    return {
        "mean_within_config_variance": mean_within,
        "mean_across_config_variance": mean_across,
        "n_configs": len(within),
        "stable": mean_within < mean_across,
    }


def _average_over_repeats(records: list[dict]) -> list[dict]:
    """One record per (question_id, fault_type, intensity), averaging sbr and the six
    cheap-signal scores across its repeats, to check whether _campaign_stability's per-run noise
    finding changes the correlation/AUROC picture once that noise is averaged out. correct and
    fault_induced_error become a majority vote across repeats rather than a continuous value,
    since AUROC needs a binary label."""
    groups: dict[tuple, list[dict]] = {}
    for r in records:
        groups.setdefault((r["question_id"], r["fault_type"], r["intensity"]), []).append(r)

    averaged = []
    for (qid, fault_type, intensity), group in groups.items():
        rec = {
            "question_id": qid,
            "fault_type": fault_type,
            "intensity": intensity,
            "sbr": statistics.mean(r["sbr"] for r in group),
            **{s: statistics.mean(r[s] for r in group) for s in SCORE_NAMES},
        }
        rec["correct"] = int(statistics.mean(r["correct"] for r in group) >= 0.5)
        rec["incorrect"] = int(not rec["correct"])
        rec["fault_induced_error"] = int(
            statistics.mean(r["fault_induced_error"] for r in group) >= 0.5
        )
        averaged.append(rec)
    return averaged


def _report(records: list[dict], label: str = "") -> dict:
    """The correlation table, best-score pick, the three AUROCs, monotonicity, and discrimination
    check: shared unchanged between the live 5-question check and the campaign-scale check, since
    it only depends on the record shape above, not on how the records were collected."""
    assert all(
        math.isfinite(r["sbr"]) and all(math.isfinite(r[s]) for s in SCORE_NAMES)
        for r in records
    ), "non-finite sbr or score"

    threshold = derive_threshold(records)
    for r in records:
        r["sbr_degraded"] = int(r["sbr"] > threshold)

    correlations = spearman_correlations(records, SCORE_NAMES)
    print(f"{label}Spearman(score, sbr):")
    for name, (rho, p) in correlations.items():
        print(f"  {name:28} rho={rho:+.3f} p={p:.3g}")
    n_questions = len({r["question_id"] for r in records})
    print(f"(these p-values treat all {len(records)} runs as independent draws; they are really "
          f"{n_questions} questions, so they are overconfident in the same way the unclustered "
          f"AUROC CI was in #43 - read the rho's sign and size, not the p-value's magnitude)")
    best = max(correlations, key=lambda n: abs(correlations[n][0]))
    best_rho, best_p = correlations[best]
    print(f"\n{label}best-correlating score (picked in-sample, on this same {len(records)}-run "
          f"set): {best} (rho={best_rho:+.3f}, p={best_p:.3g})")
    if best_rho < 0:
        print(f"rho is negative: low {best} coincides with high sbr. An AUROC below 0.5 is this "
              f"sign flip, not weak discrimination (equivalently, AUROC against the flipped "
              f"score is 1 - that value).")

    print(f"\n{label}degraded threshold (median sbr over faulted runs): {threshold:.3f}")
    print(f"{label}(AUROC confidence intervals below are cluster-bootstrapped by question)")
    sbr_auroc = auroc_for(records, best, "sbr_degraded")
    print(f"AUROC of {best} against sbr_degraded: {sbr_auroc['auroc']:.3f} "
          f"(95% CI {sbr_auroc['ci'][0]:.3f}-{sbr_auroc['ci'][1]:.3f})")

    n_incorrect = sum(r["incorrect"] for r in records)
    if 0 < n_incorrect < len(records):
        correctness_auroc = auroc_for(records, best, "incorrect")
        print(f"AUROC of {best} against final-answer incorrectness (independent of the scored "
              f"samples, {n_incorrect}/{len(records)} runs incorrect): "
              f"{correctness_auroc['auroc']:.3f} "
              f"(95% CI {correctness_auroc['ci'][0]:.3f}-{correctness_auroc['ci'][1]:.3f})")
    else:
        correctness_auroc = None
        print(f"AUROC against final-answer incorrectness: not computable, "
              f"{n_incorrect}/{len(records)} runs incorrect (no variation in the label)")

    # Raw incorrectness is mostly question difficulty; this label isolates damage the fault
    # actually caused (correct on the clean run of the same question, wrong under the fault).
    n_fault_induced = sum(r["fault_induced_error"] for r in records)
    if 0 < n_fault_induced < len(records):
        fault_induced_auroc = auroc_for(records, best, "fault_induced_error")
        print(f"AUROC of {best} against fault_induced_error (correct clean, wrong faulted, "
              f"{n_fault_induced}/{len(records)} runs): {fault_induced_auroc['auroc']:.3f} "
              f"(95% CI {fault_induced_auroc['ci'][0]:.3f}-{fault_induced_auroc['ci'][1]:.3f})")
    else:
        fault_induced_auroc = None
        print(f"AUROC against fault_induced_error: not computable, "
              f"{n_fault_induced}/{len(records)} runs fault-induced (no variation in the label)")

    means = mean_by_intensity(records, best)
    if best_rho >= 0:
        monotonic = means.get("low", 0) < means.get("medium", 0) < means.get("high", 0)
        direction = "increases low -> medium -> high"
    else:
        monotonic = means.get("low", 0) > means.get("medium", 0) > means.get("high", 0)
        direction = "decreases low -> medium -> high (consistent with the negative rho above)"
    print(f"\n{label}monotonicity by intensity for {best}: " + ", ".join(
        f"{k}={means[k]:.3f}" for k in ("low", "medium", "high") if k in means
    ))
    print(f"{direction}: {monotonic}")

    a_vals = [r[best] for r in records if r["fault_type"] == "stale_vector_index" and r["intensity"] == "high"]
    b_vals = [r[best] for r in records if r["fault_type"] == "reranker_degradation" and r["intensity"] == "high"]
    a_mean, a_sd = sum(a_vals) / len(a_vals), statistics.pstdev(a_vals)
    b_mean, b_sd = sum(b_vals) / len(b_vals), statistics.pstdev(b_vals)
    u, u_p = mannwhitneyu(a_vals, b_vals)
    print(f"\n{label}discrimination at 'high': stale_vector_index={a_mean:.3f}+/-{a_sd:.3f} "
          f"(n={len(a_vals)}) vs reranker_degradation={b_mean:.3f}+/-{b_sd:.3f} "
          f"(n={len(b_vals)}), Mann-Whitney U p={u_p:.3g}")

    return {
        "records": records,
        "correlations": {k: list(v) for k, v in correlations.items()},
        "best_score": best,
        "sbr_threshold": threshold,
        "sbr_auroc": sbr_auroc,
        "correctness_auroc": correctness_auroc,
        "fault_induced_auroc": fault_induced_auroc,
        "mean_by_intensity": means,
        "discrimination": {
            "stale_vector_index": {"mean": a_mean, "sd": a_sd, "n": len(a_vals)},
            "reranker_degradation": {"mean": b_mean, "sd": b_sd, "n": len(b_vals)},
            "mannwhitneyu_p": u_p,
        },
    }


def main_campaign():
    """Issue 30's acceptance check, run against issue 31's real campaign instead of a fresh
    5-question check. Pure analysis over already-computed data: no model calls, no GPU."""
    records, lambda_fit = _load_campaign_records()
    rho_by_lambda = lambda_fit["rho_by_lambda"]
    print(f"[campaign] sbr uses lambda={lambda_fit['best_lambda']} (campaign.py's own fit); "
          f"rho(sbr, correctness drop) by lambda: "
          + ", ".join(f"{k}={v:+.3f}" for k, v in rho_by_lambda.items()))
    if all(v < 0 for v in rho_by_lambda.values()):
        spread = max(rho_by_lambda.values()) - min(rho_by_lambda.values())
        print(f"every lambda in the grid gives a negative rho (spread {spread:.3f}): this "
              f"'best' lambda is not a meaningfully constrained fit, just the least-negative "
              f"option, and the negative sign means higher sbr went with a *smaller* "
              f"correctness drop on this campaign - the opposite of sbr's intended direction, "
              f"and the open question for the metric itself, not something this PR resolves.")

    summary = _report(records, label="[campaign] ")
    summary["lambda_fit"] = lambda_fit
    stability = _campaign_stability(records, summary["best_score"])
    print(f"\n[campaign] stability across all {stability['n_configs']} (question, fault, "
          f"intensity) configs' 3 repeats each: mean within-config variance="
          f"{stability['mean_within_config_variance']:.5f}, mean across-config (same question) "
          f"variance={stability['mean_across_config_variance']:.5f}")
    print(f"stable (mean within-config variance smaller): {stability['stable']}")
    summary["stability"] = stability

    averaged_records = _average_over_repeats(records)
    print(f"\n[campaign-averaged] {len(averaged_records)} configs, sbr and scores averaged "
          f"across their 3 repeats (correct/fault_induced_error are a majority vote across "
          f"repeats, not a continuous value) - does the instability above wash out once "
          f"per-run noise is averaged away:")
    summary["averaged"] = _report(averaged_records, label="[campaign-averaged] ")
    if summary["averaged"]["best_score"] != summary["best_score"]:
        print(f"\nnote: the best-correlating score differs between the raw pass "
              f"({summary['best_score']}) and the averaged pass ({summary['averaged']['best_score']}), "
              f"so their monotonicity/discrimination results above are two different scores, not "
              f"the same score measured before and after averaging - only the correlation and "
              f"AUROC *magnitudes* are a fair before/after comparison.")

    os.makedirs(config.RESULTS_DIR, exist_ok=True)
    with open(CAMPAIGN_OUTPUT_PATH, "w") as f:
        json.dump(summary, f, indent=2, default=float)
    print(f"\nwrote {CAMPAIGN_OUTPUT_PATH}")


def main():
    examples = load_questions(num_questions=NUM_CHECKED)
    client = ModelClient(model_name=config.AGENT_MODEL_NAME)
    index = RetrievalIndex()
    memory = MemoryStore()
    entailment_model = EntailmentModel()

    memory.write(examples[0].id, first_supporting_sentence(examples[0]))
    run_traced(client, examples[0], index, memory, None)

    records = []
    for ex in examples:
        seed = config.SEED + zlib.crc32(ex.id.encode())

        memory.write(ex.id, first_supporting_sentence(ex))
        _reseed(seed)
        clean_run, clean_trace = run_traced(client, ex, index, memory, None)

        for fault_type, target in FAULT_TARGETS.items():
            for intensity in INTENSITIES:
                memory.write(ex.id, first_supporting_sentence(ex))
                spec = FaultSpec(fault_type, target, intensity)
                _reseed(seed)
                faulted_run, faulted_trace = run_traced(client, ex, index, memory, spec)
                records.append(
                    _record(
                        ex, fault_type, intensity, clean_run, clean_trace, faulted_trace,
                        faulted_run, entailment_model,
                    )
                )

    summary = _report(records)
    best = summary["best_score"]

    stability_vals = []
    for rep in range(STABILITY_REPEATS):
        ex = examples[0]
        seed = config.SEED + zlib.crc32(ex.id.encode()) + rep
        memory.write(ex.id, first_supporting_sentence(ex))
        _reseed(seed)
        clean_run, clean_trace = run_traced(client, ex, index, memory, None)
        memory.write(ex.id, first_supporting_sentence(ex))
        spec = FaultSpec(STABILITY_FAULT, FAULT_TARGETS[STABILITY_FAULT], STABILITY_INTENSITY)
        _reseed(seed)
        faulted_run, faulted_trace = run_traced(client, ex, index, memory, spec)
        rec = _record(
            ex, STABILITY_FAULT, STABILITY_INTENSITY, clean_run, clean_trace, faulted_trace,
            faulted_run, entailment_model,
        )
        stability_vals.append(rec[best])
    stability_variance = statistics.pvariance(stability_vals)
    # Same question (examples[0]) as the stability repeats, varying only fault/intensity, so
    # question-to-question difficulty is not mixed into this comparison.
    same_question_vals = [r[best] for r in records if r["question_id"] == examples[0].id]
    same_question_variance = statistics.pvariance(same_question_vals)
    print(f"\nstability: {best} across {STABILITY_REPEATS} repeats of the same config: "
          f"{[f'{v:.3f}' for v in stability_vals]}, variance={stability_variance:.5f}")
    print(f"variance across that same question's other {len(same_question_vals)} "
          f"fault/intensity configurations: {same_question_variance:.5f}")
    print(f"stability variance small relative to that (n={STABILITY_REPEATS} repeats, so this "
          f"comparison is itself noisy, not conclusive): "
          f"{stability_variance < same_question_variance}")

    summary["stability"] = {
        "values": stability_vals,
        "variance": stability_variance,
        "same_question_variance": same_question_variance,
    }

    os.makedirs(config.RESULTS_DIR, exist_ok=True)
    output_path = os.path.join(config.RESULTS_DIR, "calibration_check.json")
    with open(output_path, "w") as f:
        json.dump(
            summary,
            f,
            indent=2,
            default=float,  # numpy scalars (roc_auc_score, mannwhitneyu, spearmanr) aren't json-native
        )
    print(f"\nwrote {output_path}")


def cli():
    parser = argparse.ArgumentParser()
    parser.add_argument("--campaign", action="store_true",
                         help="analyze issue 31's real campaign instead of running a fresh "
                              "5-question check")
    args = parser.parse_args()
    if args.campaign:
        main_campaign()
    else:
        main()


if __name__ == "__main__":
    cli()
