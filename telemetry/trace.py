"""Per-run execution traces: every pipeline node's output, latency, and error flag.

Tracing is a cross-cutting concern, so it hooks into run_pipeline through its `call` parameter
instead of putting timing code in each node. The point is to give the cheap-signal calibration
real latency and error numbers to check the proposal's premise against: semantic faults should
leave infrastructure signals unchanged while the final answer degrades.
"""

import logging
import time
from dataclasses import dataclass, field

from agents.dataset import HotpotExample
from agents.pipeline import MemoryStore, PipelineRun
from agents.retrieval import RetrievalIndex
from baseline.model_client import ModelClient
from chaos.injector import FaultSpec, inject_and_run

log = logging.getLogger(__name__)

NODES = ("planner", "retriever", "memory", "researcher", "verifier", "answer")
# Nodes whose output is model generated, where an empty result stands in for a failed call.
# Retriever and memory are excluded: an empty memory note is a legitimate fault effect
# (partial_memory_write), not an infrastructure error.
_GENERATED = {"planner", "researcher", "verifier", "answer"}


@dataclass
class NodeTrace:
    output: object
    latency_ms: float
    had_error: bool


@dataclass
class ExecutionTrace:
    nodes: dict[str, NodeTrace] = field(default_factory=dict)

    def traced_call(self, node_name, fn, *args):
        """Runs fn(*args), recording the node's output, wall clock latency, and error flag.

        An exception is logged and recorded as had_error, then re-raised: a crashed run has no
        answer to score, and substituting a fallback would invent data. An empty generation
        (empty string, or no non-empty sample) is flagged without raising.
        """
        start = time.perf_counter()
        try:
            output = fn(*args)
        except Exception:
            log.exception("node %s raised", node_name)
            elapsed = (time.perf_counter() - start) * 1000
            self.nodes[node_name] = NodeTrace(None, elapsed, True)
            raise
        elapsed = (time.perf_counter() - start) * 1000
        self.nodes[node_name] = NodeTrace(
            output, elapsed, node_name in _GENERATED and _is_empty(output)
        )
        return output


def _is_empty(output) -> bool:
    if isinstance(output, str):
        return not output.strip()
    if isinstance(output, list):
        return not any(s.text.strip() for s in output)
    return False


def run_traced(
    client: ModelClient,
    example: HotpotExample,
    retrieval_index: RetrievalIndex,
    memory: MemoryStore,
    fault: FaultSpec | None,
) -> tuple[PipelineRun, ExecutionTrace]:
    trace = ExecutionTrace()
    run = inject_and_run(client, example, retrieval_index, memory, fault, call=trace.traced_call)
    return run, trace
