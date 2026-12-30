# Модуль: src/mmsearch/anonymize.py
# [AI: Claude Opus 5.6] Модуль згенеровано за вимогами протоколу безпеки.
"""Деідентифікація журналу пошукових запитів перед аналізом моделлю."""
from __future__ import annotations

import csv
import hashlib
import hmac
import re
import sys

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
PHONE = re.compile(r"\+?\d[\d\s()-]{8,}\d")
DROP = {"ip", "user_name"}


def pseudonym(value: str, key: bytes) -> str:
    """Стійкий псевдонім: без ключа відновити зв'язок неможливо."""
    return "USER_" + hmac.new(key, value.encode(), hashlib.sha256).hexdigest()[:8]


def clean_text(text: str) -> str:
    """Прибирає з тексту запиту адреси, IP і телефони."""
    text = EMAIL.sub("[EMAIL]", text)
    text = IPV4.sub("[IP]", text)
    return PHONE.sub("[PHONE]", text)


def anonymize_row(row: dict[str, str], key: bytes) -> dict[str, str]:
    out = {k: v for k, v in row.items() if k not in DROP}
    out["user"] = pseudonym(row["user"], key)
    out["time"] = row["time"][:13] + ":00"  # точність до години
    out["query"] = clean_text(row["query"])
    return out


def main(src: str, dst: str, key: bytes) -> int:
    with open(src, encoding="utf-8", newline="") as f:
        rows = [anonymize_row(r, key) for r in csv.DictReader(f)]
    with open(dst, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return len(rows)


if __name__ == "__main__":
    import os

    secret = os.environ.get("ANON_KEY")
    if not secret:
        sys.exit("Задайте секретний ключ у змінній середовища ANON_KEY")
    print("Оброблено рядків:", main(sys.argv[1], sys.argv[2], secret.encode()))
