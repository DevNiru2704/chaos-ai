"""Computes semantic entropy and naive predictive entropy over a set of sampled answers.

Discrete semantic entropy (the paper's main method): cluster the M sampled answers by
bidirectional entailment, estimate each cluster's probability by summing the (length-normalized)
probabilities of its members, then take the entropy of that distribution over clusters.

Naive predictive entropy (baseline comparison): entropy computed directly over the M individual
samples' length-normalized log-probabilities, ignoring semantic equivalence. The paper reports
this as a weaker signal than the clustered version, since it treats every distinct surface form
as a distinct outcome even when two answers mean the same thing.
"""

import math

from baseline.entailment import Cluster
from baseline.model_client import Sample


def _softmax(values: list[float]) -> list[float]:
    if not values:
        return []
    m = max(values)
    exps = [math.exp(v - m) for v in values]
    total = sum(exps)
    return [e / total for e in exps]


def discrete_semantic_entropy(samples: list[Sample], clusters: list[Cluster]) -> float:
    """Entropy over cluster probabilities, each cluster's probability being the sum of its
    members' length-normalized sequence probabilities, renormalized across all samples."""
    per_sample_log_probs = [s.length_normalized_log_prob for s in samples]
    per_sample_probs = _softmax(per_sample_log_probs)

    cluster_probs = []
    for cluster in clusters:
        cluster_probs.append(sum(per_sample_probs[i] for i in cluster.members))

    entropy = -sum(p * math.log(p) for p in cluster_probs if p > 0)
    return entropy


def naive_predictive_entropy(samples: list[Sample]) -> float:
    """Entropy over the raw sample distribution, with no entailment clustering."""
    per_sample_log_probs = [s.length_normalized_log_prob for s in samples]
    probs = _softmax(per_sample_log_probs)
    return -sum(p * math.log(p) for p in probs if p > 0)
