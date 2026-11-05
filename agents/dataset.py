"""Loads a HotpotQA subset for the Phase B multi-agent pipeline.

HotpotQA's "distractor" configuration pairs each question with a small per-question candidate
set of paragraphs (the gold supporting paragraphs plus distractors), and ships the supporting
facts needed to check whether the system used the right evidence, not just whether it produced
the right answer string (proposal Section 15.3).
"""

import random
from dataclasses import dataclass

from datasets import load_dataset

from agents import config


@dataclass
class HotpotExample:
    id: str
    question: str
    answer: str
    # Each entry is (paragraph title, list of sentences), HotpotQA's native shape.
    context: list[tuple[str, list[str]]]
    # Each entry is (paragraph title, sentence index), HotpotQA's native shape.
    supporting_facts: list[tuple[str, int]]


def load_questions(
    num_questions: int = config.NUM_QUESTIONS,
    seed: int = config.SEED,
) -> list[HotpotExample]:
    ds = load_dataset("hotpotqa/hotpot_qa", "distractor", split="validation")
    rng = random.Random(seed)
    indices = rng.sample(range(len(ds)), num_questions)

    examples = []
    for idx in indices:
        row = ds[idx]
        context = list(zip(row["context"]["title"], row["context"]["sentences"]))
        supporting_facts = list(
            zip(row["supporting_facts"]["title"], row["supporting_facts"]["sent_id"])
        )
        examples.append(
            HotpotExample(
                id=row["id"],
                question=row["question"],
                answer=row["answer"],
                context=context,
                supporting_facts=supporting_facts,
            )
        )
    return examples
