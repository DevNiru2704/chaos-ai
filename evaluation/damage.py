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

Second round, per Ariyan's follow-up review on the same PR:
- `_retrieval_damage` now ranks survivors against each other, not against their absolute index,
  so a paragraph that merely drops out of the top-k no longer also displaces the ones that stay
  (it reduces to the old set-difference fraction exactly, not approximately, when nothing is
  reordered).
- `_contradiction_above_floor` divides by `(1 - floor)` instead of only subtracting it, so the
  maximum possible damage is 1, not `1 - floor`.
- `_sample_list_damage` computes the clean-vs-clean floor once per node instead of once per
  faulted sample.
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
    entailment_model: EntailmentModel,
    faulted_text: str,
    clean_text: str,
    floor: float | None = None,
) -> float:
    """contradiction_prob(faulted, clean), with the NLI model's own self-contradiction score on
    the clean text subtracted out and the remainder rescaled to [0, 1], so comparing identical
    text nets to exactly 0 and the maximum possible damage stays 1 rather than `1 - floor`.
    `floor` can be passed in by a caller that already computed it, to avoid recomputing the same
    clean-vs-clean NLI call for every comparison against the same clean text."""
    raw = entailment_model.contradiction_prob(faulted_text, clean_text)
    if floor is None:
        floor = entailment_model.contradiction_prob(clean_text, clean_text)
    if floor >= 1.0:
        return 0.0
    return max(0.0, (raw - floor) / (1.0 - floor))


def _retrieval_damage(clean_indices: list[int], faulted_indices: list[int]) -> float:
    """Mean position displacement among paragraphs that survive in both runs, plus the maximum
    displacement k for each one that dropped out of the top-k, normalized to [0, 1]. Displacement
    is each survivor's rank among survivors only, not its absolute index, so a paragraph dropping
    out never itself displaces the ones that remain, only an actual reorder does. Reduces exactly
    to the old plain set-difference fraction when paragraphs are only added or removed, never
    reordered."""
    k = len(clean_indices)
    if k == 0:
        return 0.0
    survivors = {idx for idx in clean_indices if idx in faulted_indices}
    clean_rank = {idx: i for i, idx in enumerate(idx for idx in clean_indices if idx in survivors)}
    faulted_rank = {
        idx: i for i, idx in enumerate(idx for idx in faulted_indices if idx in survivors)
    }
    displacements = [
        abs(clean_rank[idx] - faulted_rank[idx]) if idx in survivors else k
        for idx in clean_indices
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
    the clean run's single top sample, not sample i against sample i. The floor is computed once
    for `clean_top`, not once per faulted sample."""
    if not clean_samples or not faulted_samples:
        return 0.0
    clean_top = max(clean_samples, key=lambda s: s.length_normalized_log_prob).text
    floor = entailment_model.contradiction_prob(clean_top, clean_top)
    scores = [
        _contradiction_above_floor(entailment_model, faulted.text, clean_top, floor=floor)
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
