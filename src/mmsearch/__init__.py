"""Ядро мультимодального векторного пошуку «текст — зображення»."""
from .index import VectorIndex
from .metrics import mrr, recall_at_k, reciprocal_ranks

__all__ = ["VectorIndex", "mrr", "recall_at_k", "reciprocal_ranks"]
__version__ = "0.1.0"
