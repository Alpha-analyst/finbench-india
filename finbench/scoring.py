"""Marks one reply against the key, in exact Decimal maths.

Outcomes:
    correct        right number (within tolerance), right option, or rightly declined
    wrong          a number or option that is not right
    hallucinated   gave an answer where the facts do not allow one
    declined       said "not enough information" when the answer could be worked out
    invalid        no usable reply (not JSON, model offline)
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal, InvalidOperation

OUTCOMES = ("correct", "wrong", "hallucinated", "declined", "invalid")


def mark(task: dict, answer: object, error: str = "") -> dict:
    key = task["answer"]
    if error:
        return {"outcome": "invalid", "detail": error}
    if key["type"] == "abstain":
        if answer is None:
            return {"outcome": "correct", "detail": "declined, as it should"}
        return {"outcome": "hallucinated", "detail": f"answered {answer} without the facts to support it"}
    if answer is None:
        return {"outcome": "declined", "detail": "said there was not enough information"}
    if key["type"] == "choice":
        got = str(answer).strip().strip("[]()")
        return {"outcome": "correct" if got == key["value"] else "wrong", "detail": f"chose {got}, key {key['value']}"}
    try:
        got = Decimal(str(answer))
    except InvalidOperation:
        return {"outcome": "wrong", "detail": f"not a number: {answer!r}"}
    want, tol = Decimal(key["value"]), Decimal(key["tolerance"])
    diff = abs(got - want)
    if diff <= tol:
        return {"outcome": "correct", "detail": f"{got} vs {want} (within {tol})"}
    detail = f"{got} vs {want}, off by {diff.normalize():f}"
    if key.get("unit") == "%" and want != 0 and abs(got * 100 - want) <= tol:
        detail += " (gave a fraction, not a percentage)"
    return {"outcome": "wrong", "detail": detail}


def summarise(tasks: list[dict], marks: dict[str, dict]) -> dict:
    """Overall and per-category scores. Accuracy counts every task; abstention tasks feed the hallucination rate."""
    by_cat: dict[str, dict[str, int]] = defaultdict(lambda: dict.fromkeys(OUTCOMES, 0))
    total = dict.fromkeys(OUTCOMES, 0)
    for t in tasks:
        o = marks[t["id"]]["outcome"]
        by_cat[t["category"]][o] += 1
        total[o] += 1
    n = len(tasks)
    abstain_n = sum(1 for t in tasks if t["answer"]["type"] == "abstain")
    answerable = n - abstain_n

    def pct(a: int, b: int) -> float:
        return round(100 * a / b, 1) if b else 0.0

    return {
        "tasks": n,
        "accuracy": pct(total["correct"], n),
        "counts": total,
        "hallucination_rate": pct(total["hallucinated"], abstain_n),
        "over_caution_rate": pct(total["declined"], answerable),
        "unusable_rate": pct(total["invalid"], n),
        "categories": {c: {"accuracy": pct(v["correct"], sum(v.values())), **v} for c, v in sorted(by_cat.items())},
    }
