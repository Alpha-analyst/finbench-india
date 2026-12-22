"""The answer key: rebuilt from data, structurally sound, and spot-checked against sums done by hand."""
import importlib.util
import json
from decimal import Decimal

from finbench.build import Builder
from finbench.runner import ROOT, TASKS_FILE, load_tasks

BENCH = load_tasks()
TASKS = {t["id"]: t for t in BENCH["tasks"]}

# Worked out by hand with a calculator, independently of build.py.
HAND = {
    "INFY-revenue-growth": "6.06", "TCS-revenue-growth": "5.99", "INFY-equity-growth": "8.75", "TCS-equity-growth": "4.88",
    "INFY-FY25-liabilities": "52700", "TCS-FY24-liabilities": "55130",
    "INFY-FY25-closing-cash": "24455", "TCS-FY25-closing-cash": "8342",
    "TCS-FY25-equity-ratio": "60.00", "INFY-asset-turnover": "1.137",
    "INFY-FY25-revenue-in-billion": "1629.90", "TCS-FY25-equity-in-million": "957710",
    "HDFCBANK-price-return": "26.27", "TCS-price-return": "-6.97",
    "RELIANCE-bonus-adjusted-return": "-14.18", "WIPRO-bonus-adjusted-return": "9.25",
    "TCS-total-return": "-3.77", "WIPRO-total-return": "11.75",
    "TCS-dividends-total": "124.00", "RELIANCE-dividends-total": "5.00", "ITC-dividend-yield": "3.27",
}


def test_file_matches_data():
    assert json.loads(TASKS_FILE.read_text(encoding="utf-8"))["tasks"] == Builder().build()


def test_sixty_unique_tasks():
    assert BENCH["count"] == len(BENCH["tasks"]) == 60
    assert len(TASKS) == 60


def test_hand_checked_values():
    for tid, want in HAND.items():
        assert Decimal(TASKS[tid]["answer"]["value"]) == Decimal(want), tid


def test_every_task_is_complete():
    for t in BENCH["tasks"]:
        a = t["answer"]
        assert t["question"] and t["facts"] and t["working"] and t["sources"], t["id"]
        assert a["type"] in ("number", "choice", "abstain")
        if a["type"] == "number":
            Decimal(a["value"]), Decimal(a["tolerance"])
        if a["type"] == "choice":
            assert a["value"] in a["options"]


def test_bonus_traps_differ_from_naive_answer():
    for sym in ("RELIANCE", "WIPRO"):
        t = TASKS[f"{sym}-bonus-adjusted-return"]
        assert any("bonus" in f.lower() for f in t["facts"])
        assert Decimal(t["answer"]["value"]) > Decimal("-20")      # the naive unadjusted change is a far bigger fall


def test_notes_hide_one_error_each_or_none():
    notes = [t for t in BENCH["tasks"] if t["category"] == "error-spotting"]
    assert len(notes) == 8
    assert sum(t["answer"]["value"] == "0" for t in notes) == 2


def test_abstain_tasks_give_no_answer_in_facts():
    for t in BENCH["tasks"]:
        if t["answer"]["type"] == "abstain":
            text = " ".join(t["facts"]).lower()
            for word in ("net profit", "ebitda", "earnings per share", "fy2022-23", "shares outstanding", "net interest"):
                assert word not in text, (t["id"], word)


def test_independent_recheck_agrees():
    """recheck/recheck.py redoes all 60 from figures read again at source, without using finbench."""
    spec = importlib.util.spec_from_file_location("recheck", ROOT / "recheck" / "recheck.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    res = mod.check(BENCH["tasks"])
    assert len(res) == 60 and not [k for k, (ok, _) in res.items() if not ok]


def test_recheck_catches_a_wrong_key():
    spec = importlib.util.spec_from_file_location("recheck", ROOT / "recheck" / "recheck.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    bad = json.loads(json.dumps([TASKS["INFY-revenue-growth"], TASKS["NOTE-07"]]))
    bad[0]["answer"]["value"], bad[1]["answer"]["value"] = "6.16", "2"
    assert not any(ok for ok, _ in mod.check(bad).values())


def test_conversion_tasks_state_the_precision():
    assert all("to 4 decimal places" in TASKS[f"{c}-FY25-revenue-in-lakh-crore"]["question"] for c in ("INFY", "TCS"))
