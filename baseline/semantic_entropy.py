"""Computes semantic entropy and naive predictive entropy over a set of sampled answers.

Discrete semantic entropy (the paper's main method): cluster the M sampled answers by
bidirectional entailment, estimate each cluster's probability by summing the (length-normalized)
probabilities of its members, then take the entropy of that distribution over clusters.

Naive predictive entropy (baseline comparison): the Monte Carlo estimate of the model's
predictive entropy over token sequences, i.e. the mean negative log-likelihood of the M sampled
answers, ignoring semantic equivalence. The paper reports this as a weaker signal than the
clustered version, since it treats every distinct surface form as a distinct outcome even when
two answers mean the same thing. Two variants are provided: length-normalized (the default
score) and unnormalized.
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
    """Length-normalized predictive entropy: the mean negative per-token log-likelihood of the
    sampled answers, with no entailment clustering. Higher means the model is less certain.

    This is a Monte Carlo estimate of entropy over sequences. It is not the entropy of a
    softmax over the samples, which sits near ln(M) whenever the samples have similar
    probabilities and so carries almost no signal (see issue #15).
    """
    if not samples:
        return 0.0
    return -sum(s.length_normalized_log_prob for s in samples) / len(samples)


def naive_predictive_entropy_unnormalized(samples: list[Sample]) -> float:
    """Unnormalized predictive entropy: the mean negative total sequence log-likelihood."""
    if not samples:
        return 0.0
    return -sum(s.log_prob for s in samples) / len(samples)
