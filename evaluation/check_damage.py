"""Acceptance check for issue 27: damage at the directly faulted node should be higher than
damage at nodes upstream of it, the first real (not simulated) evidence that node_damage behaves
sensibly, before issue #28 builds a weighted sum on top of it.

Runs the same 5 questions through a clean run and each of the 4 "high" intensity faults from
PR #38 and PR #39's own checks (20 paired runs), scores every node, and compares the directly
faulted node's damage against each node upstream of it (a node the fault could not have reached,
by data dependency in agents/pipeline.py's run_pipeline, not just call order: `memory` does not
depend on `retriever`'s output or vice versa, even though retriever runs first).

Each question's clean run and its 4 faulted runs are reseeded to the same per-question seed
(common random numbers) right before each one starts. Without this, the planner resamples its
query independently every run, so "upstream" nodes often showed large damage from sampling noise
alone, nothing to do with the fault, which sank the first version of this check to 10/20. Faults
still diverge from the shared seed downstream, since they change the prompt text the model
conditions on, not the sampling itself.

Run from the repo root: python -m evaluation.check_damage
"""

import zlib

import torch

from agents import config
from agents.check_pipeline import first_supporting_sentence
from agents.dataset import load_questions
from agents.pipeline import MemoryStore
from agents.retrieval import RetrievalIndex
from baseline.entailment import EntailmentModel
from baseline.model_client import ModelClient
from chaos.injector import FAULT_TARGETS, FaultSpec
from evaluation.damage import node_damage
from telemetry.trace import run_traced

NUM_CHECKED = 5
MIN_PASSES = 16

# Which traced node each fault directly lands on, and which nodes the fault cannot have reached
# (no data dependency on or from the faulted node, per run_pipeline's actual wiring).
_FAULT_NODE = {
    "stale_vector_index": "retriever",
    "embedding_drift": "retriever",
    "reranker_degradation": "retriever",
    "partial_memory_write": "memory",
}
_UPSTREAM_NODES = {
    "retriever": ("planner", "memory"),
    "memory": ("planner", "retriever"),
}


def _reseed(seed: int) -> None:
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def main():
    examples = load_questions(num_questions=NUM_CHECKED)
    client = ModelClient(model_name=config.AGENT_MODEL_NAME)
    index = RetrievalIndex()
    memory = MemoryStore()
    entailment_model = EntailmentModel()

    # Untimed warm-up, same reason telemetry.check_trace does one: first-call costs should not
    # land on whichever question/fault happens to run first.
    memory.write(examples[0].id, first_supporting_sentence(examples[0]))
    run_traced(client, examples[0], index, memory, None)

    passes = 0
    total = 0
    for ex in examples:
        seed = config.SEED + zlib.crc32(ex.id.encode())

        memory.write(ex.id, first_supporting_sentence(ex))
        _reseed(seed)
        _, clean_trace = run_traced(client, ex, index, memory, None)

        for fault_type, target in FAULT_TARGETS.items():
            memory.write(ex.id, first_supporting_sentence(ex))
            spec = FaultSpec(fault_type, target, "high")
            _reseed(seed)
            _, faulted_trace = run_traced(client, ex, index, memory, spec)

            faulted_node = _FAULT_NODE[fault_type]
            damage_at_fault = node_damage(
                faulted_node,
                clean_trace.nodes[faulted_node].output,
                faulted_trace.nodes[faulted_node].output,
                entailment_model,
            )
            upstream_damage = {
                n: node_damage(
                    n,
                    clean_trace.nodes[n].output,
                    faulted_trace.nodes[n].output,
                    entailment_model,
                )
                for n in _UPSTREAM_NODES[faulted_node]
            }

            total += 1
            ok = all(damage_at_fault > d for d in upstream_damage.values())
            passes += ok
            print(
                f"{'OK  ' if ok else 'FAIL'} {ex.id} {fault_type:22} "
                f"{faulted_node}={damage_at_fault:.3f} upstream={upstream_damage}"
            )

    print(f"{passes}/{total} paired runs had higher damage at the faulted node than upstream")
    assert passes >= MIN_PASSES, f"expected at least {MIN_PASSES}/{total}, got {passes}/{total}"


if __name__ == "__main__":
    main()
