"""Second, independent check of the answer key.

    python recheck/recheck.py            # prints every task and exits 1 on any mismatch

It does not import finbench or finengine and does not read data/. The figures in source_figures.csv were read again
from the sources on 22 Dec 2026 (see README, "How the key was checked"), and every sum is written out here a second
time in exact fractions. An AI assistant (Claude) did this pass. It is not a person's hand-check; that is the separate
checked_by_hand column in tasks/review.csv.
"""
from __future__ import annotations

import csv
import json
import sys
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
with open(HERE / "source_figures.csv", encoding="utf-8") as fh:
    S = {r["key"]: sum((F(p) for p in r["value"].split("+")), F(0)) for r in csv.DictReader(fh)}


def change(new: F, old: F) -> F:
    return (new / old - 1) * 100


def expected() -> dict[str, F]:
    e: dict[str, F] = {}
    for c in ("INFY", "TCS"):
        for item in ("revenue", "equity"):
            e[f"{c}-{item}-growth"] = change(S[f"{c}25_{item}"], S[f"{c}24_{item}"])
        for y in ("25", "24"):
            k = f"{c}{y}_"
            e[f"{c}-FY{y}-liabilities"] = S[k + "assets"] - S[k + "equity"]
            e[f"{c}-FY{y}-closing-cash"] = S[k + "cash_close"]             # the printed figure, not our own sum
            e[f"{c}-FY{y}-equity-ratio"] = 100 * S[k + "equity"] / S[k + "assets"]
        e[f"{c}-asset-turnover"] = 2 * S[f"{c}25_revenue"] / (S[f"{c}25_assets"] + S[f"{c}24_assets"])
    e["INFY-FY25-revenue-in-lakh-crore"] = S["INFY25_revenue"] / 100_000
    e["TCS-FY25-revenue-in-lakh-crore"] = S["TCS25_revenue"] / 100_000
    e["INFY-FY25-revenue-in-billion"] = S["INFY25_revenue"] / 100
    e["TCS-FY25-equity-in-million"] = S["TCS25_equity"] * 10
    for s in ("INFY", "TCS", "HDFCBANK", "LT", "SBIN", "HINDUNILVR", "TATASTEEL"):
        e[f"{s}-price-return"] = change(S[s + "_p25"], S[s + "_p24"])
    for s in ("INFY", "TCS", "HINDUNILVR"):
        e[f"{s}-total-return"] = change(S[s + "_p25"] + S[s + "_div"], S[s + "_p24"])
    for s in ("SBIN", "LT", "HDFCBANK", "TATASTEEL", "ITC"):
        e[f"{s}-dividend-yield"] = 100 * S[s + "_div"] / S[s + "_p24"]
    for s in ("TCS", "INFY", "HINDUNILVR", "ITC"):
        e[f"{s}-dividends-total"] = S[s + "_div"]
    # 1:1 bonus. Worked from the holder's side: 1 share becomes 2, so nothing is "adjusted".
    e["RELIANCE-bonus-adjusted-return"] = change(2 * S["RELIANCE_p25"], S["RELIANCE_p24"])
    e["RELIANCE-total-return"] = change(2 * S["RELIANCE_p25"] + S["RELIANCE_div_prebonus"], S["RELIANCE_p24"])
    e["RELIANCE-dividends-total"] = S["RELIANCE_div_prebonus"] / 2
    e["WIPRO-bonus-adjusted-return"] = change(2 * S["WIPRO_p25"], S["WIPRO_p24"])
    e["WIPRO-total-return"] = change(2 * S["WIPRO_p25"] + 2 * S["WIPRO_div"], S["WIPRO_p24"])
    return e


def r1(x: F) -> str:
    """Round half up to one decimal, as the notes print growth."""
    n = (x * 10 + F(1, 2)).__floor__()
    return f"{n // 10}.{n % 10}"


def notes() -> dict[str, list[tuple[str, bool]]]:
    """Each sentence of each analyst note: (text the sentence must contain, is that text true?)."""
    s = S
    infy_g, tcs_g = r1(change(s["INFY25_revenue"], s["INFY24_revenue"])), r1(change(s["TCS25_revenue"], s["TCS24_revenue"]))
    infy_eq = r1(change(s["INFY25_equity"], s["INFY24_equity"]))
    return {
        "NOTE-01": [("1,62,990 crore", s["INFY25_revenue"] == 162990), ("growth of 9.1%", infy_g == "9.1"),
                    ("rose to ₹96,203 crore", s["INFY24_equity"] < s["INFY25_equity"] == 96203),
                    ("24,455 crore", s["INFY25_cash_close"] == 24455)],
        "NOTE-02": [("grew 6.0% to ₹2,55,324 crore", tcs_g == "6.0" and s["TCS25_revenue"] == 255324),
                    ("1,59,629 crore", s["TCS25_assets"] == 159629),
                    ("fell to ₹8,342 lakh", s["TCS25_cash_close"] == F(8342, 100)),          # crore figure vs lakh claim
                    ("95,771 crore", s["TCS25_equity"] == 95771)],
        "NOTE-03": [("1,48,903 crore", s["INFY25_assets"] == 148903), ("69,203 crore", s["INFY25_equity"] == 69203),
                    ("grew 6.1%", infy_g == "6.1"),
                    ("from ₹14,786 crore to ₹24,455 crore", (s["INFY24_cash_close"], s["INFY25_cash_close"]) == (14786, 24455))],
        "NOTE-04": [("from ₹91,319 crore to ₹95,771 crore", (s["TCS24_equity"], s["TCS25_equity"]) == (91319, 95771)),
                    ("2,55,324 crore", s["TCS25_revenue"] == 255324),
                    ("increased during FY2024-25", s["TCS25_cash_close"] > s["TCS24_cash_close"]),
                    ("1,59,629 crore", s["TCS25_assets"] == 159629)],
        "NOTE-05": [("grew 8.8%", infy_eq == "8.8"), ("1,62,990 crore", s["INFY25_revenue"] == 162990),
                    ("1,37,814 crore at 31 March 2025", s["INFY25_assets"] == 137814),
                    ("24,455 crore", s["INFY25_cash_close"] == 24455)],
        "NOTE-06": [("₹2971.7 and FY2024-25 at ₹1275.1", (s["RELIANCE_p24"], s["RELIANCE_p25"]) == (F("2971.7"), F("1275.1"))),
                    ("one bonus share for every share held in October 2024", True),           # NSE: Bonus 1:1, ex 28 Oct 2024
                    ("lost 57.1%", r1(-change(2 * s["RELIANCE_p25"], s["RELIANCE_p24"])) == "57.1"),
                    ("₹10 per share in August 2024", s["RELIANCE_div_prebonus"] == 10)],       # ex 19 Aug 2024
        "NOTE-07": [("grew 6.0%", tcs_g == "6.0"),
                    ("1,59,629 crore and total equity ₹95,771 crore", (s["TCS25_assets"], s["TCS25_equity"]) == (159629, 95771)),
                    ("fell to ₹8,342 crore", s["TCS24_cash_close"] > s["TCS25_cash_close"] == 8342),
                    ("₹124 per share, including a ₹66 special", s["TCS_div"] == 124)],
        "NOTE-08": [("grew 6.1% to ₹1,62,990 crore", infy_g == "6.1" and s["INFY25_revenue"] == 162990),
                    ("grew 8.8% to ₹96,203 crore", infy_eq == "8.8" and s["INFY25_equity"] == 96203),
                    ("rose to ₹24,455 crore", s["INFY24_cash_close"] < s["INFY25_cash_close"] == 24455),
                    ("₹49 per share", s["INFY_div"] == 49)],
    }


# The figure each unanswerable question would need, and why the facts given cannot supply it.
MISSING = {
    "INFY-net-profit-abstain": ("net profit", "revenue and equity alone do not give profit"),
    "TCS-ebitda-margin-abstain": ("ebitda", "no cost or profit figure given"),
    "INFY-pe-ratio-abstain": ("earnings", "no earnings per share or profit given"),
    "TCS-revenue-fy23-abstain": ("fy2022-23", "two later years do not fix an earlier one"),
    "RELIANCE-market-cap-abstain": ("shares outstanding", "no share count given"),
    "HDFCBANK-nim-abstain": ("interest", "no interest income or earning assets given"),
}


def check(tasks: list[dict]) -> dict[str, tuple[bool, str]]:
    exp, nts, out = expected(), notes(), {}
    for t in tasks:
        tid, a = t["id"], t["answer"]
        if a["type"] == "number":
            want, got = exp[tid], F(a["value"])
            places = len(a["value"].partition(".")[2])
            out[tid] = (abs(want - got) <= F(1, 2 * 10**places), f"redone: {float(want):.4f}; key: {a['value']}")
        elif a["type"] == "choice":
            parts = [p.split("] ", 1)[1].strip() for p in t["question"].split("NOTE: ", 1)[1].split("[")[1:]]
            rows = nts[tid]
            read = len(parts) == len(rows) and all(txt in p for p, (txt, _) in zip(parts, rows, strict=True))
            false = [str(i) for i, (_, ok) in enumerate(rows, 1) if not ok]
            out[tid] = (read and (false or ["0"]) == [a["value"]], f"false sentences: {', '.join(false) or 'none'}; key: {a['value']}")
        else:
            word, why = MISSING[tid]
            out[tid] = (word not in " ".join(t["facts"]).lower(), why)
    return out


def main() -> int:
    tasks = json.loads((HERE.parent / "tasks" / "tasks.json").read_text(encoding="utf-8"))["tasks"]
    res = check(tasks)
    for tid, (ok, note) in res.items():
        print(f"{'ok  ' if ok else 'FAIL'} {tid:38} {note}")
    bad = [k for k, (ok, _) in res.items() if not ok]
    print(f"\n{len(res) - len(bad)} of {len(res)} agree with the key")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
