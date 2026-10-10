"""End-to-end baseline run: sample answers, cluster them, compute entropies, score against
references, and report semantic entropy's ability to detect wrong (hallucinated) answers.

Scope note: this script is meant to run over a small question count for a quick smoke test.
The full benchmark run (mid-October deliverable) raises BASELINE_NUM_QUESTIONS considerably;
see docs/PHASE_PLAN.md issue #1.
"""

import json
import os
import random
import time

from sklearn.metrics import roc_auc_score

from baseline import config
from baseline.dataset import is_correct, load_questions
from baseline.entailment import EntailmentModel, cluster_answers
from baseline.model_client import ModelClient
from baseline.selfcheckgpt import selfcheckgpt_nli_score
from baseline.semantic_entropy import (
    discrete_semantic_entropy,
    naive_predictive_entropy,
    naive_predictive_entropy_unnormalized,
)

BOOTSTRAP_RESAMPLES = 1000


def bootstrap_auroc_ci(labels: list[int], scores: list[float], seed: int = config.SEED) -> list[float]:
    """95% percentile bootstrap interval for AUROC, resampling questions with replacement.
    Resamples that contain only one label are skipped, since AUROC is undefined for them."""
    rng = random.Random(seed)
    n = len(labels)
    aurocs = []
    for _ in range(BOOTSTRAP_RESAMPLES):
        idx = [rng.randrange(n) for _ in range(n)]
        resampled = [labels[i] for i in idx]
        if len(set(resampled)) < 2:
            continue
        aurocs.append(roc_auc_score(resampled, [scores[i] for i in idx]))
    aurocs.sort()
    return [aurocs[int(0.025 * len(aurocs))], aurocs[int(0.975 * len(aurocs)) - 1]]


def run() -> dict:
    print(f"Loading {config.NUM_QUESTIONS} questions from {config.DATASET} (seed={config.SEED})...")
    questions = load_questions()

    print(f"Loading model {config.MODEL_NAME}...")
    model_client = ModelClient()
    print(f"Loading NLI model {config.NLI_MODEL_NAME}...")
    entailment_model = EntailmentModel()

    records = []
    for i, example in enumerate(questions):
        start = time.time()
        samples = model_client.sample_answers(example.question)
        answers = [s.text for s in samples]
        clusters = cluster_answers(entailment_model, answers)

        se = discrete_semantic_entropy(samples, clusters)
        naive_se = naive_predictive_entropy(samples)
        naive_se_unnorm = naive_predictive_entropy_unnormalized(samples)
        scgpt_score = selfcheckgpt_nli_score(entailment_model, samples)

        # Correctness label: does the most probable sampled answer match a reference?
        most_probable = max(samples, key=lambda s: s.length_normalized_log_prob)
        correct = is_correct(most_probable.text, example.reference_answers)

        elapsed = time.time() - start
        records.append(
            {
                "question": example.question,
                "reference_answers": example.reference_answers,
                "sampled_answers": answers,
                "num_clusters": len(clusters),
                "semantic_entropy": se,
                "naive_predictive_entropy": naive_se,
                "naive_predictive_entropy_unnormalized": naive_se_unnorm,
                "selfcheckgpt_nli_score": scgpt_score,
                "top_answer": most_probable.text,
                "correct": correct,
                "elapsed_seconds": round(elapsed, 2),
            }
        )
        print(
            f"[{i + 1}/{len(questions)}] {example.question!r} -> {most_probable.text!r} "
            f"(correct={correct}, SE={se:.3f}, clusters={len(clusters)}, {elapsed:.1f}s)"
        )

    labels = [0 if r["correct"] else 1 for r in records]  # 1 = hallucinated/wrong
    se_scores = [r["semantic_entropy"] for r in records]
    naive_scores = [r["naive_predictive_entropy"] for r in records]
    naive_unnorm_scores = [r["naive_predictive_entropy_unnormalized"] for r in records]
    cluster_counts = [r["num_clusters"] for r in records]
    scgpt_scores = [r["selfcheckgpt_nli_score"] for r in records]

    summary = {
        "model": config.MODEL_NAME,
        "nli_model": config.NLI_MODEL_NAME,
        "dataset": config.DATASET,
        "num_questions": len(records),
        "num_samples_per_question": config.NUM_SAMPLES,
        "accuracy": sum(r["correct"] for r in records) / len(records),
    }

    if len(set(labels)) > 1:
        summary["semantic_entropy_auroc"] = roc_auc_score(labels, se_scores)
        summary["naive_entropy_auroc"] = roc_auc_score(labels, naive_scores)
        summary["naive_entropy_unnormalized_auroc"] = roc_auc_score(labels, naive_unnorm_scores)
        summary["cluster_count_auroc"] = roc_auc_score(labels, cluster_counts)
        summary["selfcheckgpt_nli_auroc"] = roc_auc_score(labels, scgpt_scores)
        summary["auroc_95ci"] = {
            "semantic_entropy": bootstrap_auroc_ci(labels, se_scores),
            "naive_entropy": bootstrap_auroc_ci(labels, naive_scores),
            "naive_entropy_unnormalized": bootstrap_auroc_ci(labels, naive_unnorm_scores),
            "cluster_count": bootstrap_auroc_ci(labels, cluster_counts),
            "selfcheckgpt_nli": bootstrap_auroc_ci(labels, scgpt_scores),
        }
    else:
        summary["auroc_note"] = (
            "All questions landed on the same correctness label in this small sample, so AUROC "
            "is undefined. Run with a larger BASELINE_NUM_QUESTIONS for a meaningful AUROC "
            "(see docs/PHASE_PLAN.md issue #1)."
        )

    os.makedirs(config.RESULTS_DIR, exist_ok=True)
    output_path = os.path.join(config.RESULTS_DIR, f"baseline_run_{config.DATASET}.json")
    with open(output_path, "w") as f:
        json.dump({"summary": summary, "records": records}, f, indent=2)

    print("\n" + "=" * 60)
    print("Summary:", json.dumps(summary, indent=2))
    print(f"Full results written to {output_path}")
    return summary


if __name__ == "__main__":
    run()
