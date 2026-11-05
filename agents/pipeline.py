"""Wires the planner, researcher, and verifier agents into one pipeline for a HotpotQA question.

Three separate LLM calls, one per role, all going through baseline/model_client.py's
ModelClient so the sampling and log-probability code is not duplicated. ModelClient only takes a
plain question string with its own fixed system message, so each role's instructions, context,
and memory note are folded into that single string rather than modifying ModelClient itself.
Every intermediate value is kept on PipelineRun so later issues (fault injection, SBR, cheap
signals) can inspect or corrupt any step without touching this file again.
"""

from dataclasses import dataclass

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
) -> PipelineRun:
    query = plan(client, example.question)

    paragraph_embeddings = retrieval_index.embed_paragraphs(example.context)
    retrieved_indices = retrieval_index.search(query, paragraph_embeddings)
    retrieved_context = ["".join(example.context[i][1]) for i in retrieved_indices]

    memory_note = memory.read(example.id)
    researcher_samples = research(client, example.question, retrieved_context, memory_note)
    draft_answer = max(researcher_samples, key=lambda s: s.length_normalized_log_prob).text

    verifier_samples = verify(client, draft_answer, retrieved_context)
    final_answer = max(verifier_samples, key=lambda s: s.length_normalized_log_prob).text

    return PipelineRun(
        query=query,
        retrieved_paragraph_indices=retrieved_indices,
        researcher_samples=researcher_samples,
        verifier_samples=verifier_samples,
        final_answer=final_answer,
    )
