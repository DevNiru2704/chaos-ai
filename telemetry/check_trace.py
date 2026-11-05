"""Sanity check for issue 26: every traced run has a complete, plausible ExecutionTrace.

Runs the same 20 combinations as the issue 25 check (5 questions x 4 faults at "high") plus the
5 clean runs, asserts no node entry is missing and every latency is plausible, and prints a
summary table. Run from the repo root: python -m telemetry.check_trace
"""

from agents import config
from agents.check_pipeline import first_supporting_sentence
from agents.dataset import load_questions
from agents.pipeline import MemoryStore
from agents.retrieval import RetrievalIndex
from baseline.model_client import ModelClient
from chaos.injector import FAULT_TARGETS, FaultSpec
from telemetry.trace import NODES, run_traced

NUM_CHECKED = 5
MAX_LATENCY_MS = 120_000  # a single node taking two minutes means something is wrong


def main():
    examples = load_questions(num_questions=NUM_CHECKED)
    client = ModelClient(model_name=config.AGENT_MODEL_NAME)
    index = RetrievalIndex()
    memory = MemoryStore()

    # Untimed warm-up, so first-call costs (kernel compilation, embedding model load) do not
    # land on whichever arm happens to run first and look like a clean-vs-faulted difference.
    memory.write(examples[0].id, first_supporting_sentence(examples[0]))
    run_traced(client, examples[0], index, memory, None)

    arms = [("clean", None)] + [
        (kind, FaultSpec(kind, target, "high")) for kind, target in FAULT_TARGETS.items()
    ]
    print(f"{'fault':22}" + "".join(f"{n:>11}" for n in NODES) + "   errors")
    for name, spec in arms:
        latency = {n: 0.0 for n in NODES}
        errors = 0
        for ex in examples:
            memory.write(ex.id, first_supporting_sentence(ex))
            _, trace = run_traced(client, ex, index, memory, spec)
            assert set(trace.nodes) == set(NODES), f"missing nodes: {set(NODES) - set(trace.nodes)}"
            for n, t in trace.nodes.items():
                assert 0 < t.latency_ms < MAX_LATENCY_MS, f"{name}/{n}: {t.latency_ms} ms"
                latency[n] += t.latency_ms / NUM_CHECKED
                errors += t.had_error
        print(f"{name:22}" + "".join(f"{latency[n]:11.1f}" for n in NODES) + f"   {errors}")
    print("mean latency per node in ms over", NUM_CHECKED, "questions")


if __name__ == "__main__":
    main()
