"""Sanity check for issue 29: every cheap-signal score is finite on the paired runs.

Scores the researcher and verifier samples of the same 5 questions as the issue 25 check, clean
and through all four faults at "high" intensity, and prints the scores next to each run's fault
type and intensity. Calibration against SBR is issue 30's job.
Run from the repo root: python -m evaluation.check_cheap_signal
"""

import math

from agents import config
from agents.check_pipeline import first_supporting_sentence
from agents.dataset import load_questions
from agents.pipeline import MemoryStore
from agents.retrieval import RetrievalIndex
from baseline.entailment import EntailmentModel
from baseline.model_client import ModelClient
from chaos.injector import FAULT_TARGETS, FaultSpec, inject_and_run
from evaluation.cheap_signal import score_run

NUM_CHECKED = 5


def main():
    examples = load_questions(num_questions=NUM_CHECKED)
    client = ModelClient(model_name=config.AGENT_MODEL_NAME)
    entailment_model = EntailmentModel()
    index = RetrievalIndex()
    memory = MemoryStore()

    arms = [("clean", "-", None)] + [
        (kind, "high", FaultSpec(kind, target, "high")) for kind, target in FAULT_TARGETS.items()
    ]
    print(f"{'fault':22}{'level':>7}{'node':>12}{'sem_ent':>9}{'naive':>9}{'selfcheck':>11}")
    for ex in examples:
        memory.write(ex.id, first_supporting_sentence(ex))
        print(f"Q: {ex.question[:90]}")
        for name, level, spec in arms:
            scores = score_run(inject_and_run(client, ex, index, memory, spec), entailment_model)
            for node, s in scores.items():
                assert all(math.isfinite(v) for v in s.values()), f"{name}/{node}: {s}"
                print(
                    f"{name:22}{level:>7}{node:>12}{s['semantic_entropy']:9.3f}"
                    f"{s['naive_entropy']:9.3f}{s['selfcheckgpt_nli']:11.3f}"
                )
    print("all scores finite")


if __name__ == "__main__":
    main()
