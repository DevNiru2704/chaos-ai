"""Acceptance check for issue 28: SBR should stay in [0, 1] by construction on every paired run,
and should separate cleanly by injected intensity (low, medium, high), even before issue 10's
experiment campaign exists to fit lambda properly (a provisional value is used here only).

Runs the same 5 questions as issue 27's check through a clean run and each of the 4 fault types
at all 3 intensities (60 faulted runs), reusing issue 27's common-random-numbers reseeding so
"upstream" nodes do not pick up sampling noise unrelated to the fault.

Run from the repo root: python -m evaluation.check_sbr
"""

import zlib
from collections import defaultdict

from agents import config
from agents.check_pipeline import first_supporting_sentence
from agents.dataset import load_questions
from agents.pipeline import MemoryStore
from agents.retrieval import RetrievalIndex
from baseline.entailment import EntailmentModel
from baseline.model_client import ModelClient
from chaos.injector import FAULT_TARGETS, INTENSITIES, FaultSpec
from evaluation.check_damage import _FAULT_NODE, _reseed
from evaluation.damage import node_damage
from evaluation.sbr import semantic_blast_radius
from telemetry.trace import NODES, run_traced

NUM_CHECKED = 5
# Not yet fit against a real experiment campaign (issue 10 does not exist yet); the simulator's
# own default is used only so this check has a concrete number to run with, per issue 28's own
# instruction not to block the rest of the issue on that dependency.
PROVISIONAL_LAM = 0.35


def main():
    examples = load_questions(num_questions=NUM_CHECKED)
    client = ModelClient(model_name=config.AGENT_MODEL_NAME)
    index = RetrievalIndex()
    memory = MemoryStore()
    entailment_model = EntailmentModel()

    memory.write(examples[0].id, first_supporting_sentence(examples[0]))
    run_traced(client, examples[0], index, memory, None)

    sbr_by_intensity = defaultdict(list)
    for ex in examples:
        seed = config.SEED + zlib.crc32(ex.id.encode())

        memory.write(ex.id, first_supporting_sentence(ex))
        _reseed(seed)
        _, clean_trace = run_traced(client, ex, index, memory, None)

        for fault_type, target in FAULT_TARGETS.items():
            for intensity in INTENSITIES:
                memory.write(ex.id, first_supporting_sentence(ex))
                spec = FaultSpec(fault_type, target, intensity)
                _reseed(seed)
                _, faulted_trace = run_traced(client, ex, index, memory, spec)

                damages = {
                    n: node_damage(
                        n,
                        clean_trace.nodes[n].output,
                        faulted_trace.nodes[n].output,
                        entailment_model,
                    )
                    for n in NODES
                }
                source = _FAULT_NODE[fault_type]
                result = semantic_blast_radius(damages, source, lam=PROVISIONAL_LAM)
                sbr = result["sbr"]
                assert 0.0 <= sbr <= 1.0, f"sbr out of range: {sbr}"
                sbr_by_intensity[intensity].append(sbr)
                print(
                    f"{ex.id} {fault_type:22}{intensity:>7} sbr={sbr:.3f} "
                    f"affected={result['affected_nodes']} depth={result['propagation_depth']} "
                    f"breadth={result['propagation_breadth']} reached_answer={result['reached_answer']}"
                )

    print("\nall sbr values in [0, 1]")
    means = {level: sum(vs) / len(vs) for level, vs in sbr_by_intensity.items()}
    print("mean sbr by intensity: " + ", ".join(f"{k}={means[k]:.3f}" for k in INTENSITIES))
    separates = means["low"] < means["medium"] < means["high"]
    print(f"separates cleanly by intensity (low < medium < high): {separates}")


if __name__ == "__main__":
    main()
