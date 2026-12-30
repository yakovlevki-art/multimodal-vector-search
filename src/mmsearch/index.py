# Модуль: src/mmsearch/index.py
# [AI: Claude Opus 5.6] Клас VectorIndex і перевірки вхідних даних
#   згенеровано за постановкою задачі. Режим: ст. 33 Закону № 2811-IX.
# [АВТОР] Творчих змін здобувача поки не внесено (див. AI_DISCLOSURE.md).
"""Точний пошук найближчих зображень за косинусною подібністю."""
from __future__ import annotations

import numpy as np


def _unit(x: np.ndarray) -> np.ndarray:
    """Нормує рядки до одиничної довжини."""
    x = np.asarray(x, dtype=np.float32)
    if x.ndim != 2:
        raise ValueError("Очікується матриця (кількість векторів, розмірність)")
    if not np.isfinite(x).all():
        raise ValueError("Вектори містять NaN або нескінченність")
    norm = np.linalg.norm(x, axis=1, keepdims=True)
    if (norm == 0).any():
        raise ValueError("Нульовий вектор неможливо нормувати")
    return x / norm


class VectorIndex:
    """Галерея векторів зображень із точним пошуком."""

    def __init__(self, ids: list[str], vectors: np.ndarray):
        if len(ids) != len(vectors):
            raise ValueError("Кількість ідентифікаторів і векторів різна")
        if len(set(ids)) != len(ids):
            raise ValueError("Ідентифікатори зображень повторюються")
        self.ids = list(ids)
        self.vectors = _unit(vectors)

    def scores(self, queries: np.ndarray) -> np.ndarray:
        """Косинусна подібність кожного запиту до кожного зображення."""
        q = _unit(queries)
        if q.shape[1] != self.vectors.shape[1]:
            raise ValueError("Розмірності запиту й галереї не збігаються")
        return q @ self.vectors.T

    def search(self, queries: np.ndarray, k: int = 10) -> list[list[tuple[str, float]]]:
        """Повертає для кожного запиту k пар (ідентифікатор, подібність)."""
        s = self.scores(queries)
        top = topk_partial(s, k)
        return [[(self.ids[j], float(s[i, j])) for j in row] for i, row in enumerate(top)]


def topk_full(scores: np.ndarray, k: int) -> np.ndarray:
    """Базовий варіант: повне сортування кожного рядка."""
    return np.argsort(-scores, axis=1, kind="stable")[:, :k]


def topk_partial(scores: np.ndarray, k: int) -> np.ndarray:
    """Часткове сортування: argpartition і впорядкування k кандидатів."""
    n = scores.shape[1]
    if not 1 <= k <= n:
        raise ValueError(f"k має бути від 1 до {n}")
    if k == n:
        return topk_full(scores, k)
    cand = np.argpartition(-scores, k - 1, axis=1)[:, :k]
    cand.sort(axis=1)
    part = np.take_along_axis(scores, cand, axis=1)
    order = np.argsort(-part, axis=1, kind="stable")
    return np.take_along_axis(cand, order, axis=1)
