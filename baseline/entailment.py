"""Bidirectional-entailment clustering of sampled answers.

Two answers are treated as semantically equivalent if each entails the other under a natural
language inference (NLI) model, per Farquhar et al.'s method. Answers are greedily assigned to
the first existing cluster they are bidirectionally entailed with, or start a new cluster.
"""

from dataclasses import dataclass, field

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from baseline import config


@dataclass
class Cluster:
    members: list[int] = field(default_factory=list)  # indices into the sample list


class EntailmentModel:
    def __init__(self, model_name: str = config.NLI_MODEL_NAME):
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name)
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model.to(self.device)
        self.model.eval()
        # deberta-large-mnli label order: 0=contradiction, 1=neutral, 2=entailment
        self.entailment_label_id = 2
        self.contradiction_label_id = 0

    @torch.no_grad()
    def entails(self, premise: str, hypothesis: str) -> bool:
        inputs = self.tokenizer(premise, hypothesis, return_tensors="pt", truncation=True).to(
            self.device
        )
        logits = self.model(**inputs).logits
        predicted = logits.argmax(dim=-1).item()
        return predicted == self.entailment_label_id

    @torch.no_grad()
    def contradiction_prob(self, premise: str, hypothesis: str) -> float:
        """Probability that `premise` contradicts `hypothesis`, for the SelfCheckGPT NLI-variant
        score (Manakul et al., EMNLP 2023). Follows the paper's formula exactly: softmax over
        only the entailment and contradiction logits, with the neutral logit dropped, so the
        score is not pulled down by an NLI model that often lands on neutral for short answers
        (flagged by review on PR #19; see docs/semantic_entropy_vs_selfcheckgpt.md)."""
        inputs = self.tokenizer(premise, hypothesis, return_tensors="pt", truncation=True).to(
            self.device
        )
        logits = self.model(**inputs).logits[0]
        two_class_logits = logits[[self.contradiction_label_id, self.entailment_label_id]]
        probs = torch.softmax(two_class_logits, dim=-1)
        return probs[0].item()

    def bidirectionally_entails(self, a: str, b: str) -> bool:
        if a.strip().lower() == b.strip().lower():
            return True
        return self.entails(a, b) and self.entails(b, a)


def cluster_answers(entailment_model: EntailmentModel, answers: list[str]) -> list[Cluster]:
    """Greedily groups `answers` into semantic-equivalence clusters."""
    clusters: list[Cluster] = []
    for i, answer in enumerate(answers):
        placed = False
        for cluster in clusters:
            representative = answers[cluster.members[0]]
            if entailment_model.bidirectionally_entails(representative, answer):
                cluster.members.append(i)
                placed = True
                break
        if not placed:
            clusters.append(Cluster(members=[i]))
    return clusters
