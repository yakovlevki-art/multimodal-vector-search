# Модуль: src/mmsearch/validate_log.py
# [AI: Claude Opus 5.6] Правила перевірки журналу згенеровано за описом полів.
"""Пошук аномалій у журналі запитів за явними правилами."""
from __future__ import annotations

import csv
import sys


def anomalies(rows: list[dict[str, str]], gallery: int) -> list[tuple[str, str]]:
    found, seen = [], set()
    for r in rows:
        qid = r["id"]
        if qid in seen:
            found.append((qid, "повторний id"))
        seen.add(qid)
        if not r["query"].strip():
            found.append((qid, "порожній запит"))
        if float(r["latency_ms"]) <= 0:
            found.append((qid, "недодатна затримка"))
        if not -1.0 <= float(r["score"]) <= 1.0:
            found.append((qid, "подібність поза [-1; 1]"))
        if not 1 <= int(r["rank"]) <= gallery:
            found.append((qid, "ранг поза галереєю"))
    return found


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8", newline="") as fh:
        for item in anomalies(list(csv.DictReader(fh)), int(sys.argv[2])):
            print(*item, sep=": ")
