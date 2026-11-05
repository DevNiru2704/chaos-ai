"""Sanity check for issue 25: each fault runs, never mutates its input, and degrades answers.

Runs the same five HotpotQA questions as the earlier checks clean and through all four faults at
"high" intensity, and prints each answer so the damage can be judged by eye. Exact numeric
damage is issue 27's job. Run from the repo root: python -m chaos.check_injector
"""

import numpy as np

from agents import config
from agents.check_pipeline import first_supporting_sentence
from agents.dataset import load_questions
from agents.pipeline import MemoryStore
from agents.retrieval import RetrievalIndex
from baseline.dataset import is_correct
from baseline.model_client import ModelClient
from chaos.injector import (
    FAULT_TARGETS,
    FaultSpec,
    embedding_drift,
    inject_and_run,
    partial_memory_write,
    reranker_degradation,
    stale_vector_index,
)

NUM_CHECKED = 5


def check_no_mutation(example, index):
    clean = index.embed_paragraphs(example.context)
    before = clean.copy()
    assert not np.allclose(embedding_drift(clean, "high", 0), clean)
    assert np.array_equal(clean, before), "embedding_drift mutated its input"

    context_before = [(t, list(s)) for t, s in example.context]
    stale = stale_vector_index(index, example.context, "high")
    assert stale.shape == clean.shape and not np.allclose(stale, clean)
    assert example.context == context_before, "stale_vector_index mutated the context"

    indices = [4, 1, 7]
    for level in ("low", "medium", "high"):
        out = reranker_degradation(indices, level)
        assert out != indices and sorted(out) == sorted(indices)
    assert indices == [4, 1, 7], "reranker_degradation mutated its input"

    note = "Some stored note."
    assert partial_memory_write(note, "high") == ""
    assert len(partial_memory_write(note, "low")) < len(note)


def main():
    examples = load_questions(num_questions=NUM_CHECKED)
    client = ModelClient(model_name=config.AGENT_MODEL_NAME)
    index = RetrievalIndex()
    memory = MemoryStore()
    check_no_mutation(examples[0], index)

    correct = {"clean": 0, **{kind: 0 for kind in FAULT_TARGETS}}
    for ex in examples:
        memory.write(ex.id, first_supporting_sentence(ex))
        print(f"Q: {ex.question}  (ref: {ex.answer!r})")
        for name, spec in [("clean", None)] + [
            (kind, FaultSpec(kind, target, "high")) for kind, target in FAULT_TARGETS.items()
        ]:
            run = inject_and_run(client, ex, index, memory, spec)
            hit = is_correct(run.final_answer, [ex.answer])
            correct[name] += hit
            print(f"   {'HIT ' if hit else 'MISS'} {name:22} -> {run.final_answer!r}")

    print(f"correct out of {NUM_CHECKED}: {correct}")


if __name__ == "__main__":
    main()
