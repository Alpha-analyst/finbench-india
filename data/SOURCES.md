# Where every number comes from

All data is real and public. Nothing is invented.

| File | Source | How it was collected |
|---|---|---|
| `filings.csv` | FY2024-25 integrated annual reports of Infosys and TCS (consolidated primary statements) | Read by hand for FinAudit AI's real-report tests (`finaudit-ai/tests/real/nse_checks.csv`). Total liabilities is not printed in either report, so tasks derive it as assets minus equity. |
| `prices.csv` | Official NSE bhavcopy closing prices, unadjusted | Last close on or before 31 March 2024 and 31 March 2025, read through the NSE Bhavcopy data service on 21 Dec 2026. |
| `corporate_actions.csv` | NSE corporate action announcements | Every dividend, bonus and demerger with an ex-date from 31 March 2024 to 31 March 2025, from the same service. Final + special dividends paid on one ex-date are summed on one row. |

Prices are **unadjusted**: Reliance and Wipro issued 1:1 bonus shares during FY2024-25, so their raw closing
prices roughly halve. Tasks on those two stocks test whether a model notices this.
ITC demerged ITC Hotels on 6 January 2025. Its price change alone does not measure what shareholders earned,
so ITC appears only in dividend tasks.
