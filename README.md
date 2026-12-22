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

Four scores come out of a run:

* **Accuracy**: share of all 60 tasks answered correctly.
* **Hallucination rate**: share of the 6 unanswerable tasks where the model made up an answer anyway.
* **Over-caution rate**: share of answerable tasks the model refused.
* **No usable reply**: share of tasks where the output was broken, had no answer, or hit the length cap (700 tokens for local models, 8,000 for online ones, which may think first).

## Run it

```bash
pip install "finbench-india @ git+https://github.com/Alpha-analyst/finbench-india.git"
# or from a clone: pip install -e ".[dev]"

ollama pull qwen2.5:7b
finbench run ollama:qwen2.5:7b      # free, runs on your computer
finbench site                        # rebuilds docs/index.html with the new scores
```

`local:<name>` does the same for any OpenAI-compatible server on your computer, such as llama.cpp (`LOCAL_AI_URL`, default
`http://localhost:8080/v1`). With no computer to spare, the **Benchmark** workflow in the Actions tab scores Ollama models on
GitHub's machines and pushes the results to a `bench-results` branch for review.

Any OpenAI-compatible service also works. It is never used by default, because it costs money and sends data off your computer:

```bash
export AI_API_URL=https://api.groq.com/openai/v1 AI_API_KEY=...   # your key; never commit it
finbench run api:openai/gpt-oss-120b

# Google Gemini
export AI_API_URL=https://generativelanguage.googleapis.com/v1beta/openai AI_API_KEY=...
AI_API_DELAY=7 finbench run api:gemini-3.8-flash     # 7 seconds between calls, for free-tier limits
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

* **No AI writes the key.** `build.py` works it out, and each task stores its formula and inputs, e.g.
  `(1275.1 − 1485.85) / 1485.85 × 100 = −14.1838%`.
* **Tolerances allow normal rounding** (±0.05 percentage points for percentages), and the scorer says when a model gave a fraction instead of a percentage.
* CI rebuilds the tasks from `data/` and fails if `tasks.json` differs, so the key cannot drift from its sources.
  21 answers are also compared with values worked out independently by calculator (`tests/test_tasks.py`).

Sources are listed in [`data/SOURCES.md`](data/SOURCES.md).

### How the key was checked

`tasks/review.csv` logs two separate checks, and the results page shows both counts.

| Check | Done by | Status |
|---|---|---|
| `recheck` | An AI assistant (Claude), 22 Dec 2026 | **60 of 60 agree** |
| `checked_by_hand` | A person | **0 of 60**: nobody has signed the key off by hand yet |

For the recheck, the figures were read again at source: the
[Infosys Form 6-K](https://www.sec.gov/Archives/edgar/data/1067491/000106749125000010/exv99w10.htm) (a different document from
the annual report first used), the [TCS Ind AS statements](https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2024-25/q4/IND%20AS/Consolidated.pdf),
and NSE prices and corporate actions (same NSE data service as before, so this catches copying mistakes, not errors in the service).
[`recheck/recheck.py`](recheck/recheck.py) then redoes every answer without using this project's code, including the truth of each
sentence in the analyst notes. If a key changes, its earlier checks are cleared.

The review also found and fixed three faults in the benchmark itself (version 1.1): two unit tasks did not say how many decimals were
wanted; the instructions used "6.06%" as an example, which is the answer to a task; and the model had to answer before showing its working.

## Results so far

| Model | Accuracy | Hallucination | Over-caution | No usable reply |
|---|---|---|---|---|
| Qwen2.5 7B (Ollama, GitHub CPU runner) | 66.7% | 0.0% | 0.0% | 0.0% |
| Gemma 3 4B (Ollama, GitHub CPU runner) | 55.0% | 16.7% | 0.0% | 3.3% |
| Llama 3.2 3B (Ollama, GitHub CPU runner) | 33.3% | 66.7% | 1.9% | 8.3% |
| SmolLM2-135M-Instruct (4-bit, llama.cpp, CPU) | 6.7% | 0.0% | 31.5% | 61.7% |
| `baseline:reference` (answers from the key; proves the marking) | 100% | 0% | 0% | 0% |
| `baseline:abstain` (refuses everything) | 10% | 0% | 100% | 0% |

SmolLM2-135M is one of the smallest chat models there is, so this shows the floor, not what AI can do. It scored **below** the baseline
that refuses everything: all 4 of its correct answers were refusals, it got no calculation right, and most replies left out the answer.
Its 0% hallucination rate comes from refusing or breaking, not from judgement.
The model file is the one shipped in the [`llm-smollm2`](https://pypi.org/project/llm-smollm2/) Python package.

The three Ollama models were scored on Dec 22, 2026 by the **Benchmark** workflow on GitHub's free machines. Qwen2.5 7B is the only one
that never made up an answer it could not know; Llama 3.2 3B invented an answer on 4 of the 6 tasks that have no answer.

## Limits

* **Small.** 60 tasks on 10 companies, and the filing-based tasks cover only Infosys and TCS. It finds kinds of mistakes; it is not a precise ranking of models.
* **Facts are given in the prompt.** It tests reasoning over supplied figures, not reading a 300-page PDF. FinAudit AI covers PDF reading.
* **Public data.** The figures are public, so a model may have seen them in training. Tasks ask for derived numbers, which a model cannot simply recall.
* Related benchmarks: IndFin-Bench (question answering on Indian filings) and IndiaFinBench (regulatory text). This one focuses on calculation, Indian units, corporate actions and declining when it should.

## Tests

```bash
pytest -q                    # 42 tests: answer key, scoring, reply parsing, runner (mock Ollama), results page
python recheck/recheck.py    # redo all 60 answers independently
```

MIT licence. Not investment advice.
