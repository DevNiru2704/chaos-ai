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

Revised per Ariyan's PR #41 review, which found the first version under-scored two of the four
faults:
- `_memory_damage` now scores the fraction of the note lost, not just whether it is a prefix,
  since `chaos/injector.py`'s `partial_memory_write` always produces a prefix (that is how
  truncation works), so the old prefix-is-zero-damage rule scored "low" and "medium" intensity
  as undamaged.
- `_retrieval_damage` is now rank-aware (position displacement, not a pure set difference), so a
  reranker that keeps every paragraph but reorders them is no longer invisible to it by
  construction, the structural problem #27's own PR noted but did not fix.
- Every contradiction-probability comparison now subtracts the NLI model's own self-contradiction
  score on the clean text (`contradiction_prob(clean, clean)`), which is not exactly 0 in
  practice, so a clean-vs-clean run nets to exactly 0 damage rather than leaking model noise into
  every `D(v)`.
- `_sample_list_damage` compares each faulted sample against the clean run's single top sample
  (by `length_normalized_log_prob`, the same selection rule used everywhere else in this project),
  not sample i against sample i, since that positional pairing was only ever meaningful as a side
  effect of check_damage.py's reseeding.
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
    return _contradiction_above_floor(entailment_model, faulted_output, clean_output)


def _contradiction_above_floor(
    entailment_model: EntailmentModel, faulted_text: str, clean_text: str
) -> float:
    """contradiction_prob(faulted, clean), with the NLI model's own self-contradiction score on
    the clean text subtracted out, so comparing identical text nets to exactly 0 rather than
    whatever noise floor the model happens to produce on that particular text."""
    raw = entailment_model.contradiction_prob(faulted_text, clean_text)
    floor = entailment_model.contradiction_prob(clean_text, clean_text)
    return max(0.0, raw - floor)


def _retrieval_damage(clean_indices: list[int], faulted_indices: list[int]) -> float:
    """Mean position displacement of the clean run's retrieved paragraphs in the faulted run's
    ranking, normalized to [0, 1]. A paragraph that stayed at the same rank contributes 0; one
    that moved contributes its rank distance; one that dropped out of the top-k entirely
    contributes the maximum displacement, k. Reduces to the old plain set-difference fraction
    when paragraphs are only added or removed, never reordered."""
    k = len(clean_indices)
    if k == 0:
        return 0.0
    faulted_rank = {idx: j for j, idx in enumerate(faulted_indices)}
    displacements = [
        abs(i - faulted_rank[idx]) if idx in faulted_rank else k
        for i, idx in enumerate(clean_indices)
    ]
    return sum(displacements) / (k * k)


def _memory_damage(clean_note: str, faulted_note: str) -> float:
    """Fraction of the clean note's length lost in the faulted note, 0 if nothing was lost
    (identical, or longer), 1 if it was wiped out entirely. `partial_memory_write` only ever
    truncates from the end, so this is the fraction truncated; it is not a measure of semantic
    content lost, just of how much of the note is still there."""
    if not clean_note:
        return 0.0
    return max(0.0, min(1.0, 1.0 - len(faulted_note) / len(clean_note)))


def _sample_list_damage(
    clean_samples: list[Sample],
    faulted_samples: list[Sample],
    entailment_model: EntailmentModel,
) -> float:
    """Mean contradiction (above the clean text's own NLI floor) between each faulted sample and
    the clean run's single top sample, not sample i against sample i."""
    if not clean_samples or not faulted_samples:
        return 0.0
    clean_top = max(clean_samples, key=lambda s: s.length_normalized_log_prob).text
    scores = [
        _contradiction_above_floor(entailment_model, faulted.text, clean_top)
        for faulted in faulted_samples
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
