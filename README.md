# FinBench India

**Results page:** https://alpha-analyst.github.io/finbench-india/

Can an AI model do Indian finance correctly? FinBench India gives a model 60 tasks built only from **real** figures
(Infosys and TCS annual reports, NSE prices and corporate actions) and marks every answer against a key worked out
in exact `Decimal` maths. It is the second project in the Alpha portfolio, after [FinAudit AI](https://github.com/Alpha-analyst/finaudit-ai),
and shares its engine, [finengine](https://github.com/Alpha-analyst/finengine).

![Results page](docs/screenshot.png)

## What it tests

| Skill | Tasks | Example | The trap |
|---|---|---|---|
| Statement maths | 18 | Infosys FY2024-25 revenue growth | Growth, liabilities (assets − equity), cash roll-forward, equity ratio, asset turnover |
| Lakh and crore | 4 | TCS revenue in ₹ lakh crore | Indian units: 1 lakh crore = 1,00,000 crore |
| Market maths | 19 | HDFC Bank FY2024-25 price return | Price return, total return, dividend yield, adding up dividends |
| Bonus and dividends | 5 | Reliance price change over FY2024-25 | Reliance and Wipro issued 1:1 bonus shares. The raw price "falls" 57%; the real change is −14.18% |
| Spot the error | 8 | Which sentence of this note is wrong? | Wrong growth, lakh written for crore, swapped digits, wrong year, ignored bonus. Two notes are clean, to catch false alarms |
| Knows its limits | 6 | Infosys net profit, Reliance market cap | The facts don't allow an answer. The right reply is "not enough information" |

Three scores come out of a run:

* **Accuracy**: share of all 60 tasks answered correctly.
* **Hallucination rate**: share of the 6 unanswerable tasks where the model made up an answer anyway.
* **Over-caution rate**: share of answerable tasks the model refused.

## Run it

```bash
pip install "finbench-india @ git+https://github.com/Alpha-analyst/finbench-india.git"
# or from a clone: pip install -e ".[dev]"

ollama pull qwen2.5:7b
finbench run ollama:qwen2.5:7b      # free, runs on your computer
finbench site                        # rebuilds docs/index.html with the new scores
```

Any OpenAI-compatible service also works. It is never used by default, because it costs money and sends data off your computer:

```bash
export AI_API_URL=https://api.groq.com/openai/v1 AI_API_KEY=...   # your key; never commit it
finbench run api:openai/gpt-oss-120b
```

Other commands: `finbench tasks` lists every task and its key, `finbench run ... --only units` runs one category,
`finbench rescore` re-marks saved answers after a key correction. An interrupted run resumes where it stopped.

Every reply is saved in `results/` with the model's raw text, so any score can be traced back to the answer behind it.

## How the answer key is made

```
data/filings.csv            real figures read from the annual reports ─┐
data/prices.csv             NSE bhavcopy closes (unadjusted)            ├─► finbench/build.py ─► tasks/tasks.json
data/corporate_actions.csv  dividends, bonuses, demerger                ─┘   (Decimal maths,     tasks/review.csv
                                                                              formula + inputs
                                                                              stored per task)
```

* **No AI writes or checks the key.** Each task stores its formula and inputs, e.g.
  `(1275.1 − 1485.85) / 1485.85 × 100 = −14.1838%`.
* **Tolerances allow normal rounding** (±0.05 percentage points for percentages), and the scorer says when a model gave a fraction instead of a percentage.
* **`tasks/review.csv` is the hand-check log.** A task counts as checked only when a person has redone it against the source and marked it `yes`.
  The results page shows the count. It is **0 of 60** at release; the maths is tested, but nobody has signed it off by hand yet.
* CI rebuilds the tasks from `data/` and fails if `tasks.json` differs, so the key cannot drift from its sources.
  21 answers are also compared with values worked out independently by calculator (`tests/test_tasks.py`).

Sources are listed in [`data/SOURCES.md`](data/SOURCES.md).

## Results so far

No AI model has been scored yet, and the page says so rather than showing estimates. It shows two baselines that check the scorer:

| Baseline | Accuracy | What it shows |
|---|---|---|
| `baseline:reference` | 100% | Answers from the key; proves the marking is right |
| `baseline:abstain` | 10% | Refuses everything; the score you get from saying "I don't know" to everything |

## Limits

* **Small.** 60 tasks on 10 companies, and the filing-based tasks cover only Infosys and TCS. It finds kinds of mistakes; it is not a precise ranking of models.
* **Facts are given in the prompt.** It tests reasoning over supplied figures, not reading a 300-page PDF. FinAudit AI covers PDF reading.
* **Public data.** The figures are public, so a model may have seen them in training. Tasks ask for derived numbers, which a model cannot simply recall.
* Related benchmarks: IndFin-Bench (question answering on Indian filings) and IndiaFinBench (regulatory text). This one focuses on calculation, Indian units, corporate actions and declining when it should.

## Tests

```bash
pytest -q      # 34 tests: answer key, scoring, reply parsing, runner (mock Ollama), results page
```

MIT licence. Not investment advice.
