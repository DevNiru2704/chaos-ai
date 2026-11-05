"""Computes per-node semantic damage between a clean and a faulted run of the same question.

Reuses baseline/entailment.py's EntailmentModel.contradiction_prob rather than building a second
NLI wrapper, per issue 27. Which formula applies depends on which pipeline node produced the
output (telemetry/trace.py's NODES: planner, retriever, memory, researcher, verifier, answer),
since contradiction probability does not make sense for a list of retrieved paragraph indices or
for a memory note's specific truncation failure mode.

Departure from the issue text: `node_damage` takes a `node_name` parameter the issue's own
signature omits. Without it, a plain `contradiction_prob` comparison cannot distinguish a memory
note's damage rule from a query or final-answer's, since both are plain strings; only the node
identity tells them apart.
"""

from baseline.entailment import EntailmentModel
from baseline.model_client import Sample

_SAMPLE_LIST_NODES = {"researcher", "verifier"}


def node_damage(
    node_name: str,
    clean_output,
    faulted_output,
    entailment_model: EntailmentModel,
) -> float:
    """Damage in [0, 1]: how much the faulted run's output at `node_name` diverges from the
    clean run's output for the same question."""
    if node_name == "retriever":
        return _retrieval_damage(clean_output, faulted_output)
    if node_name == "memory":
        return _memory_damage(clean_output, faulted_output)
    if node_name in _SAMPLE_LIST_NODES:
        return _sample_list_damage(clean_output, faulted_output, entailment_model)
    # planner (query) and answer (final_answer): a single piece of text.
    return entailment_model.contradiction_prob(faulted_output, clean_output)


def _retrieval_damage(clean_indices: list[int], faulted_indices: list[int]) -> float:
    """Fraction of the clean run's retrieved paragraphs missing from the faulted run's."""
    clean_set = set(clean_indices)
    if not clean_set:
        return 0.0
    missing = clean_set - set(faulted_indices)
    return len(missing) / len(clean_set)


def _memory_damage(clean_note: str, faulted_note: str) -> float:
    """0.0 if nothing was lost (identical, or the faulted note is a prefix of the clean one),
    1.0 if the note was wiped out entirely while the clean one was not."""
    if not faulted_note and clean_note:
        return 1.0
    if clean_note.startswith(faulted_note):
        return 0.0
    return 1.0


def _sample_list_damage(
    clean_samples: list[Sample],
    faulted_samples: list[Sample],
    entailment_model: EntailmentModel,
) -> float:
    """Mean contradiction probability between each faulted sample and the clean sample at the
    same position."""
    pairs = list(zip(clean_samples, faulted_samples))
    if not pairs:
        return 0.0
    scores = [
        entailment_model.contradiction_prob(faulted.text, clean.text) for clean, faulted in pairs
    ]
    return sum(scores) / len(scores)


def baseline_fidelity(node_name: str) -> float:
    """By construction, a clean run has no damage at any node."""
    return 1.0


def run_fidelity(
    node_name: str,
    clean_output,
    faulted_output,
    entailment_model: EntailmentModel,
) -> float:
    return 1.0 - node_damage(node_name, clean_output, faulted_output, entailment_model)
