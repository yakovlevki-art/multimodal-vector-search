import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mmsearch import VectorIndex, mrr, recall_at_k
from mmsearch.anonymize import anonymize_row, clean_text, pseudonym
from mmsearch.index import topk_full, topk_partial
from mmsearch.validate_log import anomalies


def test_partial_equals_full():
    rng = np.random.default_rng(42)
    for n in (5, 50, 1000):
        s = rng.normal(size=(20, n)).astype(np.float32)
        for k in (1, 3, n):
            assert (topk_partial(s, k) == topk_full(s, k)).all()


def test_search_finds_same_vector():
    rng = np.random.default_rng(0)
    g = rng.normal(size=(30, 16))
    ix = VectorIndex([f"img{i}" for i in range(30)], g)
    hits = ix.search(g * 7, k=3)
    assert [h[0][0] for h in hits] == ix.ids
    assert all(abs(h[0][1] - 1) < 1e-5 for h in hits)


def test_metrics_by_hand():
    s = np.array([[0.9, 0.1, 0.2], [0.5, 0.4, 0.8], [0.3, 0.2, 0.1]])
    truth = np.array([0, 0, 2])  # ранги 1, 2, 3
    assert mrr(s, truth) == pytest.approx((1 + 1 / 2 + 1 / 3) / 3)
    assert recall_at_k(s, truth, 1) == pytest.approx(1 / 3)
    assert recall_at_k(s, truth, 2) == pytest.approx(2 / 3)
    assert recall_at_k(s, truth, 3) == 1.0


def test_bad_input():
    with pytest.raises(ValueError):
        VectorIndex(["a", "a"], np.eye(2))
    with pytest.raises(ValueError):
        VectorIndex(["a"], np.zeros((1, 3)))
    with pytest.raises(ValueError):
        VectorIndex(["a", "b"], np.eye(2)).search(np.ones((1, 3)), 1)
    with pytest.raises(ValueError):
        topk_partial(np.ones((1, 3)), 4)


def test_anonymize():
    row = dict(id="1", time="2026-12-28 09:14:22", user="a@example.com", user_name="A",
               ip="192.0.2.1", query="car a@example.com 192.0.2.1", rank="1", score="0.3", latency_ms="9")
    out = anonymize_row(row, b"k")
    assert "example.com" not in str(out) and "192.0.2.1" not in str(out)
    assert "ip" not in out and "user_name" not in out
    assert out["time"] == "2026-12-28 09:00"
    assert pseudonym("a", b"k") == pseudonym("a", b"k") != pseudonym("a", b"other")
    assert clean_text("+38 067 123 45 67") == "[PHONE]"


def test_anomalies():
    base = dict(id="1", query="x", rank="1", score="0.3", latency_ms="9")
    assert anomalies([base], 10) == []
    bad = [base, base | {"rank": "11"}, base | {"id": "2", "score": "1.2", "latency_ms": "0", "query": " "}]
    assert len(anomalies(bad, 10)) == 5
