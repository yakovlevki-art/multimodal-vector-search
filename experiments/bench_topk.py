# [AI: Claude Opus 5.6] Сценарій вимірювання згенеровано за планом експерименту.
"""Порівняння повного й часткового сортування на синтетичних оцінках."""
import csv
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mmsearch.index import topk_full, topk_partial

QUERIES, K, REPEATS = 200, 10, 7


def timed(fn, s):
    fn(s, K)  # прогрів, не враховується
    t = []
    for _ in range(REPEATS):
        a = time.perf_counter()
        fn(s, K)
        t.append((time.perf_counter() - a) * 1000)
    return float(np.median(t))


def main():
    rng = np.random.default_rng(42)
    rows = []
    print(f"queries={QUERIES} k={K} repeats={REPEATS} numpy={np.__version__}")
    print(f"{'gallery':>8} {'full, ms':>10} {'partial, ms':>12} {'speedup':>8}  same")
    for n in (1_000, 10_000, 50_000, 100_000):
        s = rng.normal(size=(QUERIES, n)).astype(np.float32)
        same = bool((topk_full(s, K) == topk_partial(s, K)).all())
        a, b = timed(topk_full, s), timed(topk_partial, s)
        rows.append([n, round(a, 1), round(b, 1), round(a / b, 2), same])
        print(f"{n:>8} {a:>10.1f} {b:>12.1f} {a / b:>7.2f}x  {same}")
    out = ROOT / "experiments" / "results" / "topk.csv"
    with open(out, "w", newline="") as f:
        csv.writer(f).writerows([["gallery", "full_ms", "partial_ms", "speedup", "same"], *rows])


if __name__ == "__main__":
    main()
