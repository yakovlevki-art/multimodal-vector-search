# [AI: Claude Opus 5.6] Сценарій перевірки відповідей локальної моделі.
"""Перевіряє відповіді Qwen2.5-Coder-7B (LM Studio) за еталонами."""
import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mmsearch.index import topk_full, topk_partial
from mmsearch.validate_log import anomalies


# --- Код нижче згенерувала локальна модель. Відповіді НЕ пройшли перевірку. ---
def qwen_v1(scores, k):
    return np.argpartition(-scores, -k, axis=1)[:, -k:]


def qwen_v2(scores, k):
    partitioned_indices = np.argpartition(-scores, k - 1, axis=1)
    top_k_indices = partitioned_indices[:, :k]
    sorted_indices = np.argsort(-np.take_along_axis(scores, top_k_indices, axis=1), axis=1) + (top_k_indices.T * scores.shape[1]).T
    return sorted_indices
# ------------------------------------------------------------------------------


def report(name, fn, s, k=10):
    ref = topk_full(s, k)
    try:
        out = fn(s, k)
    except Exception as e:  # помилка виконання теж є результатом перевірки
        print(f"{name:<14} FAIL  {type(e).__name__}: {e}")
        return
    exact = float((out == ref).all(axis=1).mean())
    hit = float(np.mean([len(set(a) & set(b)) / k for a, b in zip(out.tolist(), ref.tolist())]))
    valid = float(((out >= 0) & (out < s.shape[1])).mean())
    verdict = "PASS" if exact == 1 else "FAIL"
    print(f"{name:<14} {verdict}  exact rows {exact:6.1%} | common items {hit:6.1%} | valid indices {valid:6.1%}")


print("1. Top-10 search, 200 queries x 1000 images, seed 42")
scores = np.random.default_rng(42).normal(size=(200, 1000)).astype(np.float32)
report("qwen answer 1", qwen_v1, scores)
report("qwen answer 2", qwen_v2, scores)
report("project code", topk_partial, scores)

print("\n2. Query log anomalies")
rows = list(csv.DictReader(open(ROOT / "data/sample_anonymized/query_log.csv", encoding="utf-8")))
truth = [q for q, _ in anomalies(rows, 1000)]
qwen = ["103", "106", "107"]
qwen_right_reason = ["106", "107"]
print("rules found   ", truth)
print("qwen found    ", qwen, "| missed", [q for q in truth if q not in qwen])
print(f"recall by id   {len(set(qwen) & set(truth)) / len(truth):.0%} | id and reason correct {len(qwen_right_reason) / len(truth):.0%}")
