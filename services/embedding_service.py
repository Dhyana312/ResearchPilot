"""Sentence Transformer embedding and Cross-Encoder reranking service."""

from __future__ import annotations

import logging
import threading
from typing import List, Optional, Sequence, Tuple

import numpy as np

from config.settings import get_settings

logger = logging.getLogger("researchpilot.embeddings")

_embedder_lock = threading.Lock()
_reranker_lock = threading.Lock()
_embedder_cache: dict = {}
_reranker_cache: dict = {}


class EmbeddingService:
    """Manages local SentenceTransformer embeddings and CrossEncoder reranking."""

    def __init__(
        self,
        embedding_model: Optional[str] = None,
        reranker_model: Optional[str] = None,
        enable_reranker: Optional[bool] = None,
    ) -> None:
        settings = get_settings()
        self.embedding_model_name = embedding_model or settings.embedding_model
        self.reranker_model_name = reranker_model or settings.reranker_model
        self.enable_reranker = settings.enable_reranker if enable_reranker is None else enable_reranker
        self.last_error: Optional[str] = None

    def _get_embedder(self):
        with _embedder_lock:
            if self.embedding_model_name in _embedder_cache:
                return _embedder_cache[self.embedding_model_name]
            try:
                from sentence_transformers import SentenceTransformer

                logger.info("Loading embedding model: %s", self.embedding_model_name)
                model = SentenceTransformer(self.embedding_model_name)
                _embedder_cache[self.embedding_model_name] = model
                self.last_error = None
                return model
            except Exception as exc:
                self.last_error = f"Failed to load embedding model '{self.embedding_model_name}': {exc}"
                logger.warning(self.last_error)
                return None

    def _get_reranker(self):
        if not self.enable_reranker:
            return None
        with _reranker_lock:
            if self.reranker_model_name in _reranker_cache:
                return _reranker_cache[self.reranker_model_name]
            try:
                from sentence_transformers import CrossEncoder

                logger.info("Loading cross-encoder reranker: %s", self.reranker_model_name)
                model = CrossEncoder(self.reranker_model_name)
                _reranker_cache[self.reranker_model_name] = model
                return model
            except Exception as exc:
                self.last_error = f"Cross-encoder '{self.reranker_model_name}' unavailable: {exc}"
                logger.warning(self.last_error)
                return None

    def is_embedding_available(self) -> bool:
        return self._get_embedder() is not None

    def is_reranker_available(self) -> bool:
        return self._get_reranker() is not None

    def embed_texts(self, texts: Sequence[str], batch_size: int = 32) -> Optional[List[List[float]]]:
        """Generate normalized dense embeddings for a sequence of texts."""
        if not texts:
            return []
        model = self._get_embedder()
        if model is None:
            return None
        try:
            vectors = model.encode(
                list(texts),
                batch_size=batch_size,
                show_progress_bar=False,
                normalize_embeddings=True,
                convert_to_numpy=True,
            )
            return np.asarray(vectors, dtype=np.float32).tolist()
        except Exception as exc:
            self.last_error = f"Embedding generation failed: {exc}"
            logger.exception("Embedding generation failed")
            return None

    def embed_query(self, query: str) -> Optional[List[float]]:
        """Generate a normalized embedding vector for a single query."""
        result = self.embed_texts([query])
        if result and len(result) == 1:
            return result[0]
        return None

    def rerank(self, query: str, passages: Sequence[str]) -> Optional[List[float]]:
        """Score (query, passage) pairs using a Cross-Encoder and return relevance scores."""
        if not passages:
            return []
        model = self._get_reranker()
        if model is None:
            return None
        try:
            pairs: List[Tuple[str, str]] = [(query, p[:1800]) for p in passages]
            scores = model.predict(pairs, show_progress_bar=False)
            arr = np.asarray(scores, dtype=np.float64)
            # Sigmoid normalization into 0..1 for clean UI display
            probs = 1.0 / (1.0 + np.exp(-np.clip(arr, -20.0, 20.0)))
            return [float(x) for x in probs]
        except Exception as exc:
            self.last_error = f"Reranking failed: {exc}"
            logger.warning("Cross-encoder reranking failed: %s", exc)
            return None
