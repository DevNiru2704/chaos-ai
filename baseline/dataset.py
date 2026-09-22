"""Loads a small closed-book QA subset for the baseline.

Two datasets are supported, both closed-book (no supporting document supplied, which forces
the model to answer from parametric knowledge alone, matching the paper's setup and giving it
room to hallucinate):

- "trivia_qa": TriviaQA's rc.nocontext configuration, short factual trivia questions.
- "nq_open": Natural Questions Open, short factual questions drawn from real Google search
  queries, a different question distribution than TriviaQA's trivia-style questions, used here
  for cross-dataset validation (docs/PHASE_PLAN.md issue #5).

Select via the BASELINE_DATASET environment variable (see config.py).
"""

import random
from dataclasses import dataclass

from datasets import load_dataset

from baseline import config


@dataclass
class QAExample:
    question: str
    reference_answers: list[str]


def _load_trivia_qa(num_questions: int, seed: int) -> list[QAExample]:
    ds = load_dataset("mandarjoshi/trivia_qa", "rc.nocontext", split="validation")
    rng = random.Random(seed)
    indices = rng.sample(range(len(ds)), num_questions)

    examples = []
    for idx in indices:
        row = ds[idx]
        aliases = row["answer"]["aliases"] or [row["answer"]["value"]]
        examples.append(QAExample(question=row["question"], reference_answers=aliases))
    return examples


def _load_nq_open(num_questions: int, seed: int) -> list[QAExample]:
    ds = load_dataset("google-research-datasets/nq_open", split="validation")
    rng = random.Random(seed)
    indices = rng.sample(range(len(ds)), num_questions)

    examples = []
    for idx in indices:
        row = ds[idx]
        examples.append(QAExample(question=row["question"], reference_answers=row["answer"]))
    return examples


_LOADERS = {
    "trivia_qa": _load_trivia_qa,
    "nq_open": _load_nq_open,
}


def load_questions(
    num_questions: int = config.NUM_QUESTIONS,
    seed: int = config.SEED,
    dataset: str = config.DATASET,
) -> list[QAExample]:
    if dataset not in _LOADERS:
        raise ValueError(f"Unknown dataset {dataset!r}, expected one of {sorted(_LOADERS)}")
    return _LOADERS[dataset](num_questions, seed)


def is_correct(predicted: str, reference_answers: list[str]) -> bool:
    """Loose exact-match: correct if the prediction contains any reference answer string."""
    predicted_norm = predicted.strip().lower()
    for ref in reference_answers:
        if ref.strip().lower() in predicted_norm:
            return True
    return False
