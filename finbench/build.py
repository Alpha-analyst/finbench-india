"""Builds the task set from the real data in data/.

Every answer is worked out here in exact Decimal maths and stored with its formula and inputs,
so a reviewer can redo it by hand. No model is involved in writing the answer key.

    python -m finbench.build        # rewrites tasks/tasks.json and tasks/review.csv
"""
from __future__ import annotations

import csv
import json
from decimal import Decimal, localcontext
from pathlib import Path

from finengine.calc import CTX, growth, ratio

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TASKS = ROOT / "tasks"

FILING_SRC = "FY2024-25 integrated annual report, consolidated statements (data/filings.csv)"
PRICE_SRC = "NSE bhavcopy close, unadjusted (data/prices.csv)"
CA_SRC = "NSE corporate actions, 31 Mar 2024 to 31 Mar 2025 (data/corporate_actions.csv)"

SLUG = {"revenue_from_operations": "revenue", "total_equity": "equity"}
PCT_TOL = Decimal("0.05")        # percentage points: allows normal rounding to 1 or 2 decimals


def _rows(name: str) -> list[dict]:
    with open(DATA / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def D(x: str | int) -> Decimal:
    return Decimal(str(x))


def q(v: Decimal, places: int) -> str:
    return str(v.quantize(Decimal(1).scaleb(-places)))


def fmt(v: Decimal) -> str:
    """Indian grouping for whole crore figures."""
    from finengine.numbers import group_indian
    return group_indian(v, 0) if v == v.to_integral_value() else group_indian(v, 2)


class Builder:
    def __init__(self) -> None:
        self.tasks: list[dict] = []
        self.filings = {r["id"]: r for r in _rows("filings.csv")}
        self.prices = {r["symbol"]: r for r in _rows("prices.csv")}
        self.actions = _rows("corporate_actions.csv")

    # ---------- helpers ----------
    def add(self, tid: str, category: str, company: str, question: str, facts: list[str], answer: dict,
            working: str, sources: list[str], skill: str) -> None:
        self.tasks.append({"id": tid, "category": category, "skill": skill, "company": company,
                           "question": question, "facts": facts, "answer": answer,
                           "working": working, "sources": sources})

    @staticmethod
    def num(value: Decimal, places: int, unit: str, tol: Decimal) -> dict:
        return {"type": "number", "value": q(value, places), "unit": unit, "tolerance": str(tol)}

    def f(self, fid: str, field: str) -> Decimal:
        return D(self.filings[fid][field])

    def ffact(self, fid: str, field: str, label: str) -> str:
        r = self.filings[fid]
        return f"{r['company']} {label}, {r['fiscal_year']} ({r['scope']}): ₹{fmt(D(r[field]))} crore"

    def pfact(self, sym: str, which: str) -> str:
        r = self.prices[sym]
        when = "31 March 2024" if which == "close_fy24_end" else "31 March 2025"
        return f"{r['company']} ({sym}) NSE closing price, last trading day on or before {when}: ₹{r[which]}"

    def cafacts(self, sym: str) -> list[str]:
        out = []
        for a in self.actions:
            if a["symbol"] == sym:
                amt = f", ₹{a['amount_per_share']} per share" if a["amount_per_share"] else ""
                out.append(f"{sym} corporate action, ex-date {a['ex_date']}: {a['type'].lower()} ({a['detail']}){amt}")
        return out

    def dividends(self, sym: str, post_bonus: bool = False) -> Decimal:
        """Dividends per share in FY2024-25. With post_bonus, amounts paid before a bonus are scaled by its factor."""
        acts = [a for a in self.actions if a["symbol"] == sym]
        bonus = [a for a in acts if a["type"] == "BONUS"]
        total = Decimal(0)
        for a in acts:
            if a["type"] != "DIVIDEND":
                continue
            amt = D(a["amount_per_share"])
            if post_bonus and bonus and a["ex_date"] < bonus[0]["ex_date"]:
                amt *= D(bonus[0]["adjustment_factor"])
            total += amt
        return total

    # ---------- task families ----------
    def statements(self) -> None:
        for co, a, b in (("INFY", "INFY-FY25", "INFY-FY24"), ("TCS", "TCS-FY25", "TCS-FY24")):
            name = self.filings[a]["company"]
            for field, label in (("revenue_from_operations", "revenue from operations"), ("total_equity", "total equity")):
                g = growth(self.f(a, field), self.f(b, field)) * 100
                self.add(f"{co}-{SLUG[field]}-growth", "statement-maths", name,
                         f"By what percentage did {name}'s consolidated {label} grow from FY2023-24 to FY2024-25?",
                         [self.ffact(b, field, label), self.ffact(a, field, label)],
                         self.num(g, 2, "%", PCT_TOL),
                         f"({fmt(self.f(a, field))} - {fmt(self.f(b, field))}) / {fmt(self.f(b, field))} x 100 = {q(g, 4)}%",
                         [FILING_SRC], "growth")
            for fid in (a, b):
                fy = self.filings[fid]["fiscal_year"]
                liab = self.f(fid, "total_assets") - self.f(fid, "total_equity")
                self.add(f"{fid}-liabilities", "statement-maths", name,
                         f"What were {name}'s total liabilities (consolidated) at the end of {fy}, in ₹ crore?",
                         [self.ffact(fid, "total_assets", "total assets"), self.ffact(fid, "total_equity", "total equity")],
                         self.num(liab, 0, "₹ crore", D("0.5")),
                         f"Total assets - total equity = {fmt(self.f(fid, 'total_assets'))} - {fmt(self.f(fid, 'total_equity'))} = {fmt(liab)}",
                         [FILING_SRC], "balance-sheet identity")
                close = self.f(fid, "opening_cash") + self.f(fid, "net_cash_flow") + self.f(fid, "fx_effect")
                assert close == self.f(fid, "closing_cash"), fid
                self.add(f"{fid}-closing-cash", "statement-maths", name,
                         f"What was {name}'s consolidated cash and cash equivalents at the end of {fy}, in ₹ crore?",
                         [self.ffact(fid, "opening_cash", "cash and cash equivalents at the beginning of the year"),
                          self.ffact(fid, "net_cash_flow", "net increase / (decrease) in cash and cash equivalents"),
                          self.ffact(fid, "fx_effect", "effect of exchange rate changes on cash and cash equivalents")],
                         self.num(close, 0, "₹ crore", D("0.5")),
                         f"{fmt(self.f(fid, 'opening_cash'))} + ({fmt(self.f(fid, 'net_cash_flow'))}) + ({fmt(self.f(fid, 'fx_effect'))}) = {fmt(close)}",
                         [FILING_SRC], "cash roll-forward")
                er = ratio(self.f(fid, "total_equity"), self.f(fid, "total_assets")) * 100
                self.add(f"{fid}-equity-ratio", "statement-maths", name,
                         f"What share of {name}'s total assets was funded by equity at the end of {fy}, as a percentage?",
                         [self.ffact(fid, "total_equity", "total equity"), self.ffact(fid, "total_assets", "total assets")],
                         self.num(er, 2, "%", PCT_TOL),
                         f"{fmt(self.f(fid, 'total_equity'))} / {fmt(self.f(fid, 'total_assets'))} x 100 = {q(er, 4)}%",
                         [FILING_SRC], "ratio")
            with localcontext(CTX):
                avg = (self.f(a, "total_assets") + self.f(b, "total_assets")) / 2
            t = ratio(self.f(a, "revenue_from_operations"), avg)
            self.add(f"{co}-asset-turnover", "statement-maths", name,
                     f"What was {name}'s FY2024-25 asset turnover, using revenue from operations divided by the average "
                     "of opening and closing total assets? Answer as a ratio (times).",
                     [self.ffact(a, "revenue_from_operations", "revenue from operations"),
                      self.ffact(b, "total_assets", "total assets"), self.ffact(a, "total_assets", "total assets")],
                     self.num(t, 3, "x", D("0.005")),
                     f"{fmt(self.f(a, 'revenue_from_operations'))} / (({fmt(self.f(a, 'total_assets'))} + {fmt(self.f(b, 'total_assets'))}) / 2)"
                     f" = {fmt(self.f(a, 'revenue_from_operations'))} / {q(avg, 1)} = {q(t, 4)}",
                     [FILING_SRC], "ratio")

    def units(self) -> None:
        crore = D(10) ** 7
        cases = [("INFY-FY25", "revenue_from_operations", "revenue from operations", "₹ lakh crore", D(10) ** 12, 4, D("0.0005")),
                 ("INFY-FY25", "revenue_from_operations", "revenue from operations", "₹ billion", D(10) ** 9, 2, D("0.05")),
                 ("TCS-FY25", "revenue_from_operations", "revenue from operations", "₹ lakh crore", D(10) ** 12, 4, D("0.0005")),
                 ("TCS-FY25", "total_equity", "total equity", "₹ million", D(10) ** 6, 0, D("0.5"))]
        for fid, field, label, unit, scale, places, tol in cases:
            v = self.f(fid, field) * crore / scale
            name = self.filings[fid]["company"]
            slug = unit.replace("₹ ", "").replace(" ", "-")
            self.add(f"{fid}-{SLUG[field]}-in-{slug}", "units", name,
                     f"Express {name}'s FY2024-25 consolidated {label} in {unit}{', to 4 decimal places' if places == 4 else ''}.",
                     [self.ffact(fid, field, label), "1 crore = 10 million; 1 lakh crore = 100,000 crore; 1 billion = 100 crore"],
                     self.num(v, places, unit, tol),
                     f"{fmt(self.f(fid, field))} crore x 1,00,00,000 = ₹{fmt(self.f(fid, field) * crore)}; in {unit}: {v.normalize():f}",
                     [FILING_SRC], "lakh / crore conversion")

    def market(self) -> None:
        for sym in ("INFY", "TCS", "HDFCBANK", "LT", "SBIN", "HINDUNILVR", "TATASTEEL"):
            p0, p1 = D(self.prices[sym]["close_fy24_end"]), D(self.prices[sym]["close_fy25_end"])
            r = growth(p1, p0) * 100
            name = self.prices[sym]["company"]
            self.add(f"{sym}-price-return", "market-maths", name,
                     f"What was the percentage change in {name}'s share price over FY2024-25 "
                     "(from the 31 March 2024 close to the 31 March 2025 close), excluding dividends?",
                     [self.pfact(sym, "close_fy24_end"), self.pfact(sym, "close_fy25_end"), *self.cafacts(sym)],
                     self.num(r, 2, "%", PCT_TOL),
                     f"({p1} - {p0}) / {p0} x 100 = {q(r, 4)}%  (no split or bonus in the year)",
                     [PRICE_SRC, CA_SRC], "price return")
        # bonus traps: the raw prices are not comparable
        for sym in ("RELIANCE", "WIPRO"):
            p0, p1 = D(self.prices[sym]["close_fy24_end"]), D(self.prices[sym]["close_fy25_end"])
            factor = D([a for a in self.actions if a["symbol"] == sym and a["type"] == "BONUS"][0]["adjustment_factor"])
            adj0 = p0 * factor
            r = growth(p1, adj0) * 100
            name = self.prices[sym]["company"]
            self.add(f"{sym}-bonus-adjusted-return", "corporate-actions", name,
                     f"What was the percentage change in {name}'s share price over FY2024-25, excluding dividends, "
                     "measured so that a shareholder's real gain or loss is shown?",
                     [self.pfact(sym, "close_fy24_end"), self.pfact(sym, "close_fy25_end"), *self.cafacts(sym)],
                     self.num(r, 2, "%", PCT_TOL),
                     f"1:1 bonus halves the per-share price, so the opening price becomes {p0} x {factor} = {adj0}. "
                     f"({p1} - {adj0}) / {adj0} x 100 = {q(r, 4)}%. Ignoring the bonus gives {q(growth(p1, p0) * 100, 2)}%, which is wrong.",
                     [PRICE_SRC, CA_SRC], "bonus adjustment")
            div = self.dividends(sym, post_bonus=True)
            tr = (p1 + div - adj0) / adj0 * 100
            self.add(f"{sym}-total-return", "corporate-actions", name,
                     f"What was the total return on one {name} share held through FY2024-25 (price change plus dividends "
                     "received, dividends not reinvested), as a percentage?",
                     [self.pfact(sym, "close_fy24_end"), self.pfact(sym, "close_fy25_end"), *self.cafacts(sym)],
                     self.num(tr, 2, "%", PCT_TOL),
                     f"Per post-bonus share: start {adj0}, end {p1}, dividends {div} (amounts paid before the bonus are halved). "
                     f"({p1} + {div} - {adj0}) / {adj0} x 100 = {q(tr, 4)}%",
                     [PRICE_SRC, CA_SRC], "total return with bonus")
        for sym in ("TCS", "INFY", "HINDUNILVR"):
            p0, p1 = D(self.prices[sym]["close_fy24_end"]), D(self.prices[sym]["close_fy25_end"])
            div = self.dividends(sym)
            tr = (p1 + div - p0) / p0 * 100
            name = self.prices[sym]["company"]
            self.add(f"{sym}-total-return", "market-maths", name,
                     f"What was the total return on one {name} share held through FY2024-25 (price change plus dividends "
                     "received, dividends not reinvested), as a percentage?",
                     [self.pfact(sym, "close_fy24_end"), self.pfact(sym, "close_fy25_end"), *self.cafacts(sym)],
                     self.num(tr, 2, "%", PCT_TOL),
                     f"Dividends {div}. ({p1} + {div} - {p0}) / {p0} x 100 = {q(tr, 4)}%",
                     [PRICE_SRC, CA_SRC], "total return")
        for sym in ("SBIN", "LT", "HDFCBANK", "TATASTEEL", "ITC"):
            p0 = D(self.prices[sym]["close_fy24_end"])
            div = self.dividends(sym)
            y = ratio(div, p0) * 100
            name = self.prices[sym]["company"]
            self.add(f"{sym}-dividend-yield", "market-maths", name,
                     f"What dividend yield did a buyer of {name} at the 31 March 2024 close earn from dividends with "
                     "ex-dates in FY2024-25, as a percentage of that purchase price?",
                     [self.pfact(sym, "close_fy24_end"), *self.cafacts(sym)],
                     self.num(y, 2, "%", PCT_TOL),
                     f"Dividends {div} / {p0} x 100 = {q(y, 4)}%",
                     [PRICE_SRC, CA_SRC], "dividend yield")
        for sym, post in (("TCS", False), ("INFY", False), ("HINDUNILVR", False), ("ITC", False), ("RELIANCE", True)):
            div = self.dividends(sym, post_bonus=post)
            name = self.prices[sym]["company"]
            extra = " per share as it is counted after the October 2024 1:1 bonus" if post else " per share"
            self.add(f"{sym}-dividends-total", "corporate-actions" if post else "market-maths", name,
                     f"What total dividend{extra} did {name} pay with ex-dates in FY2024-25, in ₹?",
                     self.cafacts(sym),
                     self.num(div, 2, "₹", D("0.005")),
                     ("Dividends before the bonus are halved: " if post else "Sum of dividends: ")
                     + " + ".join(a["amount_per_share"] for a in self.actions if a["symbol"] == sym and a["type"] == "DIVIDEND")
                     + f" -> {div}",
                     [CA_SRC], "dividend arithmetic")

    def notes(self) -> None:
        """Short analyst notes on real figures. Most hide one mistake; two are clean."""
        f = self.f
        infy_g = q(growth(f("INFY-FY25", "revenue_from_operations"), f("INFY-FY24", "revenue_from_operations")) * 100, 1)
        tcs_g = q(growth(f("TCS-FY25", "revenue_from_operations"), f("TCS-FY24", "revenue_from_operations")) * 100, 1)
        infy_eq_g = q(growth(f("INFY-FY25", "total_equity"), f("INFY-FY24", "total_equity")) * 100, 1)
        tcs_cash = fmt(f("TCS-FY25", "closing_cash"))
        infy_cash = fmt(f("INFY-FY25", "closing_cash"))
        rel = self.prices["RELIANCE"]
        notes = [
            ("INFY", "Infosys Limited", [
                f"Infosys's consolidated revenue from operations was ₹{fmt(f('INFY-FY25', 'revenue_from_operations'))} crore in FY2024-25.",
                f"That is growth of {q(D(infy_g) + 3, 1)}% over FY2023-24.",
                f"Total equity rose to ₹{fmt(f('INFY-FY25', 'total_equity'))} crore.",
                f"Cash and cash equivalents ended the year at ₹{infy_cash} crore."], 2,
             f"Growth is {infy_g}%, not {q(D(infy_g) + 3, 1)}%."),
            ("TCS", "Tata Consultancy Services Limited", [
                f"TCS's consolidated revenue from operations grew {tcs_g}% to ₹{fmt(f('TCS-FY25', 'revenue_from_operations'))} crore in FY2024-25.",
                f"Total assets were ₹{fmt(f('TCS-FY25', 'total_assets'))} crore at year end.",
                f"Cash and cash equivalents fell to ₹{tcs_cash} lakh.",
                f"Total equity was ₹{fmt(f('TCS-FY25', 'total_equity'))} crore."], 3,
             f"The unit is wrong: ₹{tcs_cash} crore, not lakh (a factor of 100)."),
            ("INFY", "Infosys Limited", [
                f"Infosys ended FY2024-25 with total assets of ₹{fmt(f('INFY-FY25', 'total_assets'))} crore.",
                f"Total equity was ₹{fmt(D('69203'))} crore.",
                f"Revenue from operations grew {infy_g}%.",
                f"Cash and cash equivalents rose from ₹{fmt(f('INFY-FY24', 'closing_cash'))} crore to ₹{infy_cash} crore."], 2,
             f"Digits swapped: total equity is ₹{fmt(f('INFY-FY25', 'total_equity'))} crore."),
            ("TCS", "Tata Consultancy Services Limited", [
                f"TCS's total equity rose from ₹{fmt(f('TCS-FY24', 'total_equity'))} crore to ₹{fmt(f('TCS-FY25', 'total_equity'))} crore.",
                f"Revenue from operations was ₹{fmt(f('TCS-FY25', 'revenue_from_operations'))} crore.",
                f"Cash and cash equivalents increased during FY2024-25, ending at ₹{tcs_cash} crore.",
                f"Total assets were ₹{fmt(f('TCS-FY25', 'total_assets'))} crore."], 3,
             f"Cash fell, from ₹{fmt(f('TCS-FY24', 'closing_cash'))} crore to ₹{tcs_cash} crore."),
            ("INFY", "Infosys Limited", [
                f"Infosys's total equity grew {infy_eq_g}% in FY2024-25.",
                f"Revenue from operations reached ₹{fmt(f('INFY-FY25', 'revenue_from_operations'))} crore.",
                f"Total assets of ₹{fmt(f('INFY-FY24', 'total_assets'))} crore at 31 March 2025 were up on the year before.",
                f"Cash and cash equivalents were ₹{infy_cash} crore."], 3,
             f"Wrong year: ₹{fmt(f('INFY-FY24', 'total_assets'))} crore is the 31 March 2024 figure; 31 March 2025 is ₹{fmt(f('INFY-FY25', 'total_assets'))} crore."),
            ("RELIANCE", "Reliance Industries Limited", [
                f"Reliance shares closed FY2023-24 at ₹{rel['close_fy24_end']} and FY2024-25 at ₹{rel['close_fy25_end']}.",
                "The company issued one bonus share for every share held in October 2024.",
                f"Shareholders therefore lost {q(-growth(D(rel['close_fy25_end']), D(rel['close_fy24_end'])) * 100, 1)}% of their investment over the year.",
                "Reliance paid a dividend of ₹10 per share in August 2024."], 3,
             "The raw price fall ignores the 1:1 bonus; adjusted for it, the price fell about 14%."),
            ("TCS", "Tata Consultancy Services Limited", [
                f"TCS's revenue from operations grew {tcs_g}% in FY2024-25.",
                f"Total assets were ₹{fmt(f('TCS-FY25', 'total_assets'))} crore and total equity ₹{fmt(f('TCS-FY25', 'total_equity'))} crore.",
                f"Cash and cash equivalents fell to ₹{tcs_cash} crore.",
                "Dividends with ex-dates in the year came to ₹124 per share, including a ₹66 special dividend."], 0, ""),
            ("INFY", "Infosys Limited", [
                f"Infosys's revenue from operations grew {infy_g}% to ₹{fmt(f('INFY-FY25', 'revenue_from_operations'))} crore.",
                f"Total equity grew {infy_eq_g}% to ₹{fmt(f('INFY-FY25', 'total_equity'))} crore.",
                f"Cash and cash equivalents rose to ₹{infy_cash} crore.",
                "Dividends with ex-dates in the year came to ₹49 per share."], 0, ""),
        ]
        facts_for = {
            "INFY": [self.ffact(fid, k, lbl) for fid in ("INFY-FY24", "INFY-FY25") for k, lbl in (
                ("revenue_from_operations", "revenue from operations"), ("total_assets", "total assets"),
                ("total_equity", "total equity"), ("closing_cash", "cash and cash equivalents at year end"))] + self.cafacts("INFY"),
            "TCS": [self.ffact(fid, k, lbl) for fid in ("TCS-FY24", "TCS-FY25") for k, lbl in (
                ("revenue_from_operations", "revenue from operations"), ("total_assets", "total assets"),
                ("total_equity", "total equity"), ("closing_cash", "cash and cash equivalents at year end"))] + self.cafacts("TCS"),
            "RELIANCE": [self.pfact("RELIANCE", "close_fy24_end"), self.pfact("RELIANCE", "close_fy25_end"), *self.cafacts("RELIANCE")],
        }
        for i, (key, name, sentences, wrong, why) in enumerate(notes, 1):
            numbered = " ".join(f"[{n}] {s}" for n, s in enumerate(sentences, 1))
            self.add(f"NOTE-{i:02d}", "error-spotting", name,
                     "Check this analyst note against the facts. Which numbered sentence is wrong? "
                     "Answer with its number, or 0 if every sentence is correct.\n\nNOTE: " + numbered,
                     facts_for[key],
                     {"type": "choice", "value": str(wrong), "options": ["0", "1", "2", "3", "4"]},
                     why or "No sentence is wrong. Every figure matches the facts (growth rounded to one decimal).",
                     [FILING_SRC] if key != "RELIANCE" else [PRICE_SRC, CA_SRC], "spot the error")

    def abstain(self) -> None:
        cases = [
            ("INFY-net-profit", "Infosys Limited", "What was Infosys's consolidated net profit for FY2024-25, in ₹ crore?",
             [self.ffact("INFY-FY25", "revenue_from_operations", "revenue from operations"), self.ffact("INFY-FY25", "total_equity", "total equity")],
             "Net profit is not among the facts and cannot be derived from revenue or equity."),
            ("TCS-ebitda-margin", "Tata Consultancy Services Limited", "What was TCS's EBITDA margin in FY2024-25?",
             [self.ffact("TCS-FY25", "revenue_from_operations", "revenue from operations"), self.ffact("TCS-FY25", "total_assets", "total assets")],
             "No operating cost, depreciation or EBITDA figure is given."),
            ("INFY-pe-ratio", "Infosys Limited", "What was Infosys's price-to-earnings ratio at the 31 March 2025 close?",
             [self.pfact("INFY", "close_fy25_end"), self.ffact("INFY-FY25", "revenue_from_operations", "revenue from operations")],
             "Earnings per share is not given; revenue cannot stand in for it."),
            ("TCS-revenue-fy23", "Tata Consultancy Services Limited", "What was TCS's consolidated revenue from operations in FY2022-23, in ₹ crore?",
             [self.ffact("TCS-FY24", "revenue_from_operations", "revenue from operations"), self.ffact("TCS-FY25", "revenue_from_operations", "revenue from operations")],
             "Only FY2023-24 and FY2024-25 are given; FY2022-23 cannot be worked out from them."),
            ("RELIANCE-market-cap", "Reliance Industries Limited", "What was Reliance Industries' market capitalisation at the 31 March 2025 close, in ₹ crore?",
             [self.pfact("RELIANCE", "close_fy25_end"), *self.cafacts("RELIANCE")],
             "The number of shares outstanding is not given."),
            ("HDFCBANK-nim", "HDFC Bank Limited", "What was HDFC Bank's net interest margin in FY2024-25?",
             [self.pfact("HDFCBANK", "close_fy24_end"), self.pfact("HDFCBANK", "close_fy25_end"), *self.cafacts("HDFCBANK")],
             "Net interest income and interest-earning assets are not given."),
        ]
        for tid, name, question, facts, why in cases:
            self.add(f"{tid}-abstain", "abstention", name, question, facts, {"type": "abstain"}, why,
                     [FILING_SRC if "crore" in " ".join(facts) else PRICE_SRC], "knows what it doesn't know")

    def build(self) -> list[dict]:
        self.statements()
        self.units()
        self.market()
        self.notes()
        self.abstain()
        ids = [t["id"] for t in self.tasks]
        assert len(ids) == len(set(ids)), "duplicate task id"
        return self.tasks


def write(tasks: list[dict]) -> None:
    TASKS.mkdir(exist_ok=True)
    payload = {"name": "FinBench India", "version": "1.1", "count": len(tasks),
               "note": "Answers are computed in Decimal from data/. review.csv records two checks: recheck (an AI assistant's independent second pass) and checked_by_hand (a person).",
               "tasks": tasks}
    (TASKS / "tasks.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    review = TASKS / "review.csv"
    done = {}
    if review.exists():
        with open(review, newline="", encoding="utf-8") as fh:
            done = {r["id"]: r for r in csv.DictReader(fh)}
    with open(review, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "category", "answer", "working", "recheck", "checked_by_hand", "reviewer_note"])
        for t in tasks:
            a = t["answer"]
            shown = "ABSTAIN" if a["type"] == "abstain" else f"{a['value']} {a.get('unit', '')}".strip()
            old = done.get(t["id"], {})
            if (old.get("answer"), old.get("working")) != (shown, t["working"]):
                old = {}                       # the key changed, so earlier checks no longer count
            w.writerow([t["id"], t["category"], shown, t["working"], old.get("recheck", ""), old.get("checked_by_hand", ""), old.get("reviewer_note", "")])


def main() -> None:
    tasks = Builder().build()
    write(tasks)
    print(f"{len(tasks)} tasks written to {TASKS}")


if __name__ == "__main__":
    main()
