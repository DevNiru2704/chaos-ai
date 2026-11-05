"""Phase A's cheap-signal detectors, applied to the multi-agent pipeline's node samples.

A connector, not new detection logic: the researcher and verifier already sample NUM_SAMPLES
completions for their own purposes, so scoring them adds only NLI model calls, no extra
generation. That "no extra LLM call" property is what makes these signals cheap.
"""

from agents.pipeline import PipelineRun
from baseline.entailment import EntailmentModel, cluster_answers
from baseline.model_client import Sample
from baseline.selfcheckgpt import selfcheckgpt_nli_score
from baseline.semantic_entropy import discrete_semantic_entropy, naive_predictive_entropy


def score_node(samples: list[Sample], entailment_model: EntailmentModel) -> dict[str, float]:
    clusters = cluster_answers(entailment_model, [s.text for s in samples])
    return {
        "semantic_entropy": discrete_semantic_entropy(samples, clusters),
        "naive_entropy": naive_predictive_entropy(samples),
        "selfcheckgpt_nli": selfcheckgpt_nli_score(entailment_model, samples),
    }


def score_run(run: PipelineRun, entailment_model: EntailmentModel) -> dict[str, dict[str, float]]:
    """Three scores for each of the two sampled nodes, keyed by node name."""
    return {
        "researcher": score_node(run.researcher_samples, entailment_model),
        "verifier": score_node(run.verifier_samples, entailment_model),
    }
