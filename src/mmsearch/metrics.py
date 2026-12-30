# Модуль: src/mmsearch/metrics.py
# [AI: Claude Opus 5.6] Функції згенеровано за формулами метрик.
"""Метрики якості пошуку."""
from __future__ import annotations

import numpy as np


def reciprocal_ranks(scores: np.ndarray, truth: np.ndarray) -> np.ndarray:
    """Обернений ранг еталона; за рівних оцінок береться гірша позиція."""
    truth = np.asarray(truth)
    target = scores[np.arange(len(truth)), truth][:, None]
    return 1.0 / (scores >= target).sum(axis=1)


def mrr(scores: np.ndarray, truth: np.ndarray) -> float:
    """Середній обернений ранг (Mean Reciprocal Rank)."""
    return float(reciprocal_ranks(scores, truth).mean())


def recall_at_k(scores: np.ndarray, truth: np.ndarray, k: int) -> float:
    """Частка запитів, для яких еталон увійшов до перших k результатів."""
    return float((reciprocal_ranks(scores, truth) >= 1.0 / k).mean())
