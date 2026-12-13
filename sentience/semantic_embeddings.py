"""Optional multilingual semantic embeddings; core SENTIENCE remains dependency-free."""
from __future__ import annotations

from typing import List, Optional


class MultilingualE5Small:
    """Lazy sentence-transformers adapter for intfloat/multilingual-e5-small.

    Install the optional semantic extra to enable this provider. The model is
    loaded only when the first vector is requested.
    """

    def __init__(self, model_name: str = "intfloat/multilingual-e5-small",
                 device: Optional[str] = None) -> None:
        self.model_name = model_name
        self.device = device
        self._model = None

    def _load(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:
                raise RuntimeError(
                    "Semantic retrieval requires the optional 'semantic' extra "
                    "(sentence-transformers); lexical fallback remains available."
                ) from exc
            kwargs = {"device": self.device} if self.device else {}
            self._model = SentenceTransformer(self.model_name, **kwargs)
        return self._model

    def _encode(self, text: str, prefix: str) -> List[float]:
        vector = self._load().encode(
            prefix + str(text), normalize_embeddings=True,
            convert_to_numpy=True, show_progress_bar=False,
        )
        return [float(value) for value in vector.tolist()]

    def embed_query(self, text: str) -> List[float]:
        return self._encode(text, "query: ")

    def embed_passage(self, text: str) -> List[float]:
        return self._encode(text, "passage: ")

    def __call__(self, text: str) -> List[float]:
        return self.embed_passage(text)
