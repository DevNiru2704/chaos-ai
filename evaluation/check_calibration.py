"""Acceptance check for issue 30: a short, honest written summary of how well the cheap-signal
detectors (issue 29) track measured SBR (issue 28), on the run sets each of those issues' own
acceptance checks already produce. Full calibration against issue 31's experiment campaign
(which does not exist yet) is explicitly out of scope; this issue's own text says starting here
and finishing later is fine.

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

The best-correlating score is still picked by |rho| on this same run set (an in-sample choice);
with only 5 questions available before issue 31's campaign exists, there isn't a larger held-out
set to pick it on instead. Flagged here rather than hidden.

Run from the repo root: python -m evaluation.check_calibration
"""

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


def _record(ex, fault_type, intensity, clean_trace, faulted_trace, faulted_run, entailment_model):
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
    return {
        "question_id": ex.id,
        "fault_type": fault_type,
        "intensity": intensity,
        "sbr": sbr,
        "correct": correct,
        "incorrect": int(not correct),
        **flat,
    }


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
        _, clean_trace = run_traced(client, ex, index, memory, None)

        for fault_type, target in FAULT_TARGETS.items():
            for intensity in INTENSITIES:
                memory.write(ex.id, first_supporting_sentence(ex))
                spec = FaultSpec(fault_type, target, intensity)
                _reseed(seed)
                faulted_run, faulted_trace = run_traced(client, ex, index, memory, spec)
                records.append(
                    _record(
                        ex, fault_type, intensity, clean_trace, faulted_trace, faulted_run,
                        entailment_model,
                    )
                )

    assert all(
        math.isfinite(r["sbr"]) and all(math.isfinite(r[s]) for s in SCORE_NAMES)
        for r in records
    ), "non-finite sbr or score"

    threshold = derive_threshold(records)
    for r in records:
        r["sbr_degraded"] = int(r["sbr"] > threshold)

    correlations = spearman_correlations(records, SCORE_NAMES)
    print("Spearman(score, sbr):")
    for name, (rho, p) in correlations.items():
        print(f"  {name:28} rho={rho:+.3f} p={p:.3g}")
    best = max(correlations, key=lambda n: abs(correlations[n][0]))
    best_rho, best_p = correlations[best]
    print(f"\nbest-correlating score (picked in-sample, on this same 60-run set): {best} "
          f"(rho={best_rho:+.3f}, p={best_p:.3g})")

    print(f"\ndegraded threshold (median sbr over faulted runs): {threshold:.3f}")
    sbr_auroc = auroc_for(records, best, "sbr_degraded")
    print(f"AUROC of {best} against sbr_degraded: {sbr_auroc['auroc']:.3f} "
          f"(95% CI {sbr_auroc['ci'][0]:.3f}-{sbr_auroc['ci'][1]:.3f}, cluster-bootstrapped by "
          f"question)")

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

    means = mean_by_intensity(records, best)
    monotonic = means.get("low", 0) < means.get("medium", 0) < means.get("high", 0)
    print(f"\nmonotonicity by intensity for {best}: " + ", ".join(
        f"{k}={means[k]:.3f}" for k in ("low", "medium", "high") if k in means
    ))
    print(f"increases low < medium < high: {monotonic}")

    a_vals = [r[best] for r in records if r["fault_type"] == "stale_vector_index" and r["intensity"] == "high"]
    b_vals = [r[best] for r in records if r["fault_type"] == "reranker_degradation" and r["intensity"] == "high"]
    a_mean, a_sd = sum(a_vals) / len(a_vals), statistics.pstdev(a_vals)
    b_mean, b_sd = sum(b_vals) / len(b_vals), statistics.pstdev(b_vals)
    u, u_p = mannwhitneyu(a_vals, b_vals)
    print(f"\ndiscrimination at 'high': stale_vector_index={a_mean:.3f}+/-{a_sd:.3f} (n={len(a_vals)}) "
          f"vs reranker_degradation={b_mean:.3f}+/-{b_sd:.3f} (n={len(b_vals)}), "
          f"Mann-Whitney U p={u_p:.3g}")

    stability_vals = []
    for rep in range(STABILITY_REPEATS):
        ex = examples[0]
        seed = config.SEED + zlib.crc32(ex.id.encode()) + rep
        memory.write(ex.id, first_supporting_sentence(ex))
        _reseed(seed)
        _, clean_trace = run_traced(client, ex, index, memory, None)
        memory.write(ex.id, first_supporting_sentence(ex))
        spec = FaultSpec(STABILITY_FAULT, FAULT_TARGETS[STABILITY_FAULT], STABILITY_INTENSITY)
        _reseed(seed)
        faulted_run, faulted_trace = run_traced(client, ex, index, memory, spec)
        rec = _record(
            ex, STABILITY_FAULT, STABILITY_INTENSITY, clean_trace, faulted_trace, faulted_run,
            entailment_model,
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
    print(f"stability variance small relative to that: "
          f"{stability_variance < same_question_variance}")

    os.makedirs(config.RESULTS_DIR, exist_ok=True)
    output_path = os.path.join(config.RESULTS_DIR, "calibration_check.json")
    with open(output_path, "w") as f:
        json.dump(
            {
                "records": records,
                "correlations": {k: list(v) for k, v in correlations.items()},
                "best_score": best,
                "sbr_threshold": threshold,
                "sbr_auroc": sbr_auroc,
                "correctness_auroc": correctness_auroc,
                "mean_by_intensity": means,
                "discrimination": {
                    "stale_vector_index": {"mean": a_mean, "sd": a_sd, "n": len(a_vals)},
                    "reranker_degradation": {"mean": b_mean, "sd": b_sd, "n": len(b_vals)},
                    "mannwhitneyu_p": u_p,
                },
                "stability": {
                    "values": stability_vals,
                    "variance": stability_variance,
                    "same_question_variance": same_question_variance,
                },
            },
            f,
            indent=2,
            default=float,  # numpy scalars (roc_auc_score, mannwhitneyu, spearmanr) aren't json-native
        )
    print(f"\nwrote {output_path}")


if __name__ == "__main__":
    main()
