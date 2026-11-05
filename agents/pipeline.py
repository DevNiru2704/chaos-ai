"""Wires the planner, researcher, and verifier agents into one pipeline for a HotpotQA question.

Three separate LLM calls, one per role, all going through baseline/model_client.py's
ModelClient so the sampling and log-probability code is not duplicated. ModelClient only takes a
plain question string with its own fixed system message, so each role's instructions, context,
and memory note are folded into that single string rather than modifying ModelClient itself.
Every intermediate value is kept on PipelineRun so later issues (fault injection, SBR, cheap
signals) can inspect or corrupt any step without touching this file again.
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from agents import config
from agents.dataset import HotpotExample
from agents.retrieval import RetrievalIndex
from baseline.model_client import ModelClient, Sample


class MemoryStore:
    """A plain dict keyed by question id, standing in for "something the system already knows."""

    def __init__(self):
        self._notes: dict[str, str] = {}

    def write(self, question_id: str, note: str) -> None:
        self._notes[question_id] = note

    def read(self, question_id: str) -> str:
        return self._notes.get(question_id, "")


def plan(client: ModelClient, question: str) -> str:
    prompt = (
        "Rewrite the question below as a short search query for a document retrieval system. "
        "Give only the query, with no explanation.\n\n"
        f"Question: {question}"
    )
    return client.sample_answers(prompt, num_samples=1)[0].text


def research(
    client: ModelClient, question: str, context: list[str], memory_note: str
) -> list[Sample]:
    context_block = "\n".join(context)
    prompt = (
        "Answer the question as briefly and factually as possible, using only the context and "
        "memory note below. Give only the answer, with no explanation.\n\n"
        f"Context:\n{context_block}\n\nMemory note: {memory_note}\n\nQuestion: {question}"
    )
    return client.sample_answers(prompt, num_samples=config.NUM_SAMPLES)


def verify(client: ModelClient, draft_answer: str, context: list[str]) -> list[Sample]:
    context_block = "\n".join(context)
    prompt = (
        "Check whether the draft answer below is supported by the context. If it is, repeat it "
        "exactly. If it is not, give the corrected answer instead. Give only the final answer, "
        "with no explanation.\n\n"
        f"Context:\n{context_block}\n\nDraft answer: {draft_answer}"
    )
    return client.sample_answers(prompt, num_samples=config.NUM_SAMPLES)


@dataclass
class PipelineRun:
    query: str
    retrieved_paragraph_indices: list[int]
    researcher_samples: list[Sample]
    verifier_samples: list[Sample]
    final_answer: str


def run_pipeline(
    client: ModelClient,
    example: HotpotExample,
    retrieval_index: RetrievalIndex,
    memory: MemoryStore,
    embed_fn: Callable[[RetrievalIndex, list[tuple[str, list[str]]]], np.ndarray] | None = None,
    rank_fn: Callable[[list[int]], list[int]] | None = None,
    note_fn: Callable[[str], str] | None = None,
    call: Callable | None = None,
) -> PipelineRun:
    """The optional hooks are where chaos/injector.py corrupts the retrieval and memory
    substrate. With none given this is the clean pipeline, so a faulted run takes the same code
    path as a clean one and differs only in what the hooks return.

    `call(node_name, fn, *args)` runs each node's step; telemetry/trace.py passes a tracer here
    to time every node. By default it just calls fn.
    """
    call = call or (lambda node, fn, *args: fn(*args))

    def retrieve(query):
        embed = embed_fn or (lambda index, context: index.embed_paragraphs(context))
        indices = retrieval_index.search(query, embed(retrieval_index, example.context))
        return rank_fn(indices) if rank_fn else indices

    def read_memory():
        note = memory.read(example.id)
        return note_fn(note) if note_fn else note

    def top_answer(samples):
        return max(samples, key=lambda s: s.length_normalized_log_prob).text

    query = call("planner", plan, client, example.question)
    retrieved_indices = call("retriever", retrieve, query)
    retrieved_context = ["".join(example.context[i][1]) for i in retrieved_indices]

    memory_note = call("memory", read_memory)
    researcher_samples = call(
        "researcher", research, client, example.question, retrieved_context, memory_note
    )
    draft_answer = top_answer(researcher_samples)

    verifier_samples = call("verifier", verify, client, draft_answer, retrieved_context)
    final_answer = call("answer", top_answer, verifier_samples)

    return PipelineRun(
        query=query,
        retrieved_paragraph_indices=retrieved_indices,
        researcher_samples=researcher_samples,
        verifier_samples=verifier_samples,
        final_answer=final_answer,
    )
