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


class EnglishE5Small:
    """Lazy English E5 adapter for intfloat/e5-small-v2.

    The optional sentence-transformers dependency is imported only when the
    first embedding is requested. No model is downloaded during package import
    or provider construction.
    """

    def __init__(self, model_name: str = "intfloat/e5-small-v2",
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


class MultilingualMMARCOCrossEncoder:
    """Optional multilingual pairwise relevance verifier for retrieval candidates.

    Returns the model's raw relevance logit. Configure the acceptance threshold
    using a separate calibration set; the default zero is a neutral logit cutoff.
    """

    def __init__(self, model_name: str = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",
                 device: Optional[str] = None) -> None:
        self.model_name = model_name
        self.device = device
        self._model = None

    def _load(self):
        if self._model is None:
            try:
                from sentence_transformers import CrossEncoder
            except ImportError as exc:
                raise RuntimeError(
                    "Semantic reranking requires the optional 'semantic' extra."
                ) from exc
            kwargs = {"device": self.device} if self.device else {}
            self._model = CrossEncoder(self.model_name, **kwargs)
        return self._model

    def score_many(self, query: str, passages: List[str]) -> List[float]:
        pairs = [(str(query), str(passage)) for passage in passages]
        if not pairs:
            return []
        scores = self._load().predict(
            pairs,
            batch_size=32,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        return [float(score) for score in scores]

    def __call__(self, query: str, passage: str) -> float:
        return self.score_many(query, [passage])[0]
