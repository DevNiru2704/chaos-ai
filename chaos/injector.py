"""Semantic fault injector for the retrieval and memory substrate.

Four faults, one layer below the prompt/response/message layers the closest prior art (MAS-FIRE,
AgentChaos, llmmas-otel) injects into. Each fault function returns a corrupted copy of whatever
it acts on and never mutates its input, since the paired comparison needs the clean and the
faulted run of the same question side by side. Shape follows feasibility/sbr_feasibility.py:
a fault type, a target component, and a low/medium/high intensity.
"""

import zlib
from dataclasses import dataclass

import numpy as np

from agents import config
from agents.dataset import HotpotExample
from agents.pipeline import MemoryStore, PipelineRun, run_pipeline
from agents.retrieval import RetrievalIndex
from baseline.model_client import ModelClient

INTENSITIES = ("low", "medium", "high")

# Which component each fault type is injected into.
FAULT_TARGETS = {
    "stale_vector_index": "vector_index",
    "embedding_drift": "vector_index",
    "reranker_degradation": "reranker",
    "partial_memory_write": "memory",
}

# Sentences dropped from the end of each paragraph before embedding (always keeps one).
_STALE_SENTENCES_DROPPED = {"low": 1, "medium": 2, "high": 3}
# Gaussian noise norm as a multiple of the embedding norm.
_DRIFT_NOISE_RATIO = {"low": 0.5, "medium": 1.0, "high": 2.0}
# Fraction of the memory note that survives the partial write.
_MEMORY_KEPT = {"low": 0.5, "medium": 0.25, "high": 0.0}


@dataclass
class FaultSpec:
    fault_type: str
    target: str
    intensity: str

    def __post_init__(self):
        if FAULT_TARGETS.get(self.fault_type) != self.target:
            raise ValueError(
                f"{self.fault_type!r} targets {FAULT_TARGETS.get(self.fault_type)!r}, "
                f"got {self.target!r}"
            )
        if self.intensity not in INTENSITIES:
            raise ValueError(f"intensity must be one of {INTENSITIES}, got {self.intensity!r}")


def stale_vector_index(
    retrieval_index: RetrievalIndex, context: list[tuple[str, list[str]]], intensity: str
) -> np.ndarray:
    """Embeddings of an older, truncated context. The paragraph text itself stays correct."""
    drop = _STALE_SENTENCES_DROPPED[intensity]
    older = [(title, sentences[: max(len(sentences) - drop, 1)]) for title, sentences in context]
    return retrieval_index.embed_paragraphs(older)


def embedding_drift(embeddings: np.ndarray, intensity: str, seed: int) -> np.ndarray:
    """Adds Gaussian noise to the paragraph embeddings, scaled relative to their norm."""
    rng = np.random.default_rng(seed)
    noise = rng.normal(size=embeddings.shape)
    noise *= (
        _DRIFT_NOISE_RATIO[intensity]
        * np.linalg.norm(embeddings, axis=1, keepdims=True)
        / np.linalg.norm(noise, axis=1, keepdims=True)
    )
    return embeddings + noise


def reranker_degradation(indices: list[int], intensity: str) -> list[int]:
    """Same paragraphs, worse order: swap the top two, rotate the top to last, or reverse."""
    if intensity == "low":
        return indices[1:2] + indices[:1] + indices[2:]
    if intensity == "medium":
        return indices[1:] + indices[:1]
    return indices[::-1]


def partial_memory_write(note: str, intensity: str) -> str:
    """Keeps only the leading part of the note, as if a multi-field update half persisted."""
    return note[: int(len(note) * _MEMORY_KEPT[intensity])]


def inject_and_run(
    client: ModelClient,
    example: HotpotExample,
    retrieval_index: RetrievalIndex,
    memory: MemoryStore,
    fault: FaultSpec | None,
    call=None,
) -> PipelineRun:
    """fault=None is exactly run_pipeline, so the clean run is not a degenerate faulted one."""
    if fault is None:
        return run_pipeline(client, example, retrieval_index, memory, call=call)

    kind, level = fault.fault_type, fault.intensity
    seed = config.SEED + zlib.crc32(example.id.encode())  # same drift for the same question
    hooks = {"call": call}
    if kind == "stale_vector_index":
        hooks["embed_fn"] = lambda index, context: stale_vector_index(index, context, level)
    elif kind == "embedding_drift":
        hooks["embed_fn"] = lambda index, context: embedding_drift(
            index.embed_paragraphs(context), level, seed
        )
    elif kind == "reranker_degradation":
        hooks["rank_fn"] = lambda indices: reranker_degradation(indices, level)
    elif kind == "partial_memory_write":
        hooks["note_fn"] = lambda note: partial_memory_write(note, level)
    return run_pipeline(client, example, retrieval_index, memory, **hooks)
