"""Per-question retrieval over HotpotQA's distractor context.

The candidate set per question is already small (typically eight to ten paragraphs), so this is
plain numpy cosine similarity over sentence embeddings, with no approximate nearest neighbor
library.
"""

import numpy as np

from agents import config


class RetrievalIndex:
    def __init__(self):
        # Loaded lazily on first use, so importing this module never touches the model.
        self._model = None

    def _get_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(config.EMBEDDING_MODEL_NAME)
        return self._model

    def embed_paragraphs(self, context: list[tuple[str, list[str]]]) -> np.ndarray:
        """One embedding vector per paragraph, built from its sentences joined together."""
        texts = ["".join(sentences) for _title, sentences in context]
        return np.asarray(self._get_model().encode(texts, convert_to_numpy=True))

    def search(
        self, query: str, paragraph_embeddings: np.ndarray, top_k: int = 3
    ) -> list[int]:
        """Indices of the top_k paragraphs by cosine similarity to the query, best first."""
        query_vec = np.asarray(self._get_model().encode([query], convert_to_numpy=True))[0]
        norms = np.linalg.norm(paragraph_embeddings, axis=1) * np.linalg.norm(query_vec)
        sims = paragraph_embeddings @ query_vec / np.where(norms == 0, 1.0, norms)
        return [int(i) for i in np.argsort(-sims)[:top_k]]
