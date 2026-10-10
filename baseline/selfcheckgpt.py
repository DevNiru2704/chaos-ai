"""SelfCheckGPT NLI-variant score, adapted to short-answer closed-book QA.

Per Manakul, Liusie and Gales (EMNLP 2023): if a model has genuine knowledge of an answer,
independently resampled responses tend to agree with it; if the answer is confabulated, the
resamples tend to diverge or contradict it. The paper's NLI variant scores a sentence by the
average probability that each of N other samples contradicts it, using a DeBERTa-v3-large
model fine-tuned on MNLI. See `docs/semantic_entropy_vs_selfcheckgpt.md` for the full method
comparison and why this variant was chosen to borrow (issue #3, issue #8 section C).

This baseline has one short answer per question rather than a multi-sentence passage, so the
"sentence under test" is the most probable sampled answer, and the "samples" are the
remaining `BASELINE_NUM_SAMPLES - 1` draws for the same question. This reuses the NLI model
the baseline already loads for entailment clustering, so no new model or generation is needed.
"""

from baseline.entailment import EntailmentModel
from baseline.model_client import Sample


def selfcheckgpt_nli_score(entailment_model: EntailmentModel, samples: list[Sample]) -> float:
    """Mean contradiction probability between the top sampled answer and each other sample.
    Higher means the other samples tend to contradict the top answer, i.e. a hallucination
    signal. Returns 0.0 if fewer than two samples are available to check against."""
    if len(samples) < 2:
        return 0.0
    top = max(samples, key=lambda s: s.length_normalized_log_prob)
    others = [s for s in samples if s is not top]
    scores = [entailment_model.contradiction_prob(other.text, top.text) for other in others]
    return sum(scores) / len(scores)
