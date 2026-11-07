"""Acceptance check for issue 30: a short, honest written summary of how well the cheap-signal
detectors (issue 29) track measured SBR (issue 28), on the run sets each of those issues' own
acceptance checks already produce. Full calibration against issue 10's experiment campaign
(which does not exist yet) is explicitly out of scope; this issue's own text says starting here
and finishing later is fine.

Reuses check_sbr.py's 5-question x 4-fault x 3-intensity sweep and reseeding, adding score_run's
six cheap-signal numbers per run plus 3 reseeded repeats of one fixed configuration for the
stability check.

Run from the repo root: python -m evaluation.check_calibration
"""

import math
import statistics
import zlib

from agents import config
from agents.check_pipeline import first_supporting_sentence
from agents.dataset import load_questions
from agents.pipeline import MemoryStore
from agents.retrieval import RetrievalIndex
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


def _record(fault_type, intensity, clean_trace, faulted_trace, faulted_run, entailment_model):
    damages = {
        n: node_damage(
            n, clean_trace.nodes[n].output, faulted_trace.nodes[n].output, entailment_model
        )
        for n in NODES
    }
    sbr = semantic_blast_radius(damages, _FAULT_NODE[fault_type], lam=PROVISIONAL_LAM)["sbr"]
    scores = score_run(faulted_run, entailment_model)
    flat = {f"{node}_{metric}": v for node, s in scores.items() for metric, v in s.items()}
    return {"fault_type": fault_type, "intensity": intensity, "sbr": sbr, **flat}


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
                        fault_type, intensity, clean_trace, faulted_trace, faulted_run,
                        entailment_model,
                    )
                )

    assert all(
        math.isfinite(r["sbr"]) and all(math.isfinite(r[s]) for s in SCORE_NAMES)
        for r in records
    ), "non-finite sbr or score"

    correlations = spearman_correlations(records, SCORE_NAMES)
    print("Spearman(score, sbr):")
    for name, (rho, p) in correlations.items():
        print(f"  {name:28} rho={rho:+.3f} p={p:.3g}")
    best = max(correlations, key=lambda n: abs(correlations[n][0]))
    best_rho, best_p = correlations[best]
    print(f"\nbest-correlating score: {best} (rho={best_rho:+.3f}, p={best_p:.3g})")

    threshold = derive_threshold(records)
    auroc = auroc_for(records, best, threshold)
    print(f"degraded threshold (median sbr over faulted runs): {threshold:.3f}")
    print(f"AUROC of {best} against that threshold: {auroc['auroc']:.3f} "
          f"(95% CI {auroc['ci'][0]:.3f}-{auroc['ci'][1]:.3f})")

    means = mean_by_intensity(records, best)
    monotonic = means.get("low", 0) < means.get("medium", 0) < means.get("high", 0)
    print(f"\nmonotonicity by intensity for {best}: " + ", ".join(
        f"{k}={means[k]:.3f}" for k in ("low", "medium", "high") if k in means
    ))
    print(f"increases low < medium < high: {monotonic}")

    a_vals = [r[best] for r in records if r["fault_type"] == "stale_vector_index" and r["intensity"] == "high"]
    b_vals = [r[best] for r in records if r["fault_type"] == "reranker_degradation" and r["intensity"] == "high"]
    a_mean = sum(a_vals) / len(a_vals)
    b_mean = sum(b_vals) / len(b_vals)
    print(f"\ndiscrimination at 'high': stale_vector_index={a_mean:.3f} vs "
          f"reranker_degradation={b_mean:.3f} (diff={abs(a_mean - b_mean):.3f})")

    across_configs_variance = statistics.pvariance([r[best] for r in records])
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
            STABILITY_FAULT, STABILITY_INTENSITY, clean_trace, faulted_trace, faulted_run,
            entailment_model,
        )
        stability_vals.append(rec[best])
    stability_variance = statistics.pvariance(stability_vals)
    print(f"\nstability: {best} across {STABILITY_REPEATS} repeats of the same config: "
          f"{[f'{v:.3f}' for v in stability_vals]}, variance={stability_variance:.5f}")
    print(f"variance across the {len(records)} different fault/intensity/question "
          f"configurations: {across_configs_variance:.5f}")
    print(f"stability variance small relative to across-configuration variance: "
          f"{stability_variance < across_configs_variance}")


if __name__ == "__main__":
    main()
