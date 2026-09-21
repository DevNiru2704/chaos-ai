"""Loads a small closed-book QA subset for the baseline.

Uses TriviaQA's rc.nocontext configuration: short factual questions with reference answers,
no supporting document supplied, which forces the model to answer from parametric knowledge
alone (i.e. gives it room to hallucinate), matching the paper's closed-book QA setup.
"""

import random
from dataclasses import dataclass

from datasets import load_dataset

from baseline import config


@dataclass
class QAExample:
    question: str
    reference_answers: list[str]


def load_questions(num_questions: int = config.NUM_QUESTIONS, seed: int = config.SEED) -> list[QAExample]:
    ds = load_dataset("mandarjoshi/trivia_qa", "rc.nocontext", split="validation")
    rng = random.Random(seed)
    indices = rng.sample(range(len(ds)), num_questions)

    examples = []
    for idx in indices:
        row = ds[idx]
        aliases = row["answer"]["aliases"] or [row["answer"]["value"]]
        examples.append(QAExample(question=row["question"], reference_answers=aliases))
    return examples


def is_correct(predicted: str, reference_answers: list[str]) -> bool:
    """Loose exact-match: correct if the prediction contains any reference answer string."""
    predicted_norm = predicted.strip().lower()
    for ref in reference_answers:
        if ref.strip().lower() in predicted_norm:
            return True
    return False
