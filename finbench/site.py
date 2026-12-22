"""Builds the public results page (docs/index.html): leaderboard, task browser, every model answer.

One self-contained file, so GitHub Pages can serve it with no build step.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from .runner import ROOT, load_results, load_tasks

DOCS = ROOT / "docs"
CATEGORY_NAMES = {
    "statement-maths": "Statement maths",
    "units": "Lakh and crore",
    "market-maths": "Market maths",
    "corporate-actions": "Bonus and dividends",
    "error-spotting": "Spot the error",
    "abstention": "Knows its limits",
}


def checked_ids(column: str = "checked_by_hand") -> list[str]:
    """Task ids marked yes in tasks/review.csv: checked_by_hand = a person, recheck = the independent AI second pass."""
    p = ROOT / "tasks" / "review.csv"
    if not p.exists():
        return []
    with open(p, newline="", encoding="utf-8") as f:
        return [r["id"] for r in csv.DictReader(f) if (r.get(column) or "").strip().lower().startswith(("yes", "y", "true", "1"))]


def build(out: Path = DOCS) -> Path:
    bench = load_tasks()
    results = load_results()
    data = {
        "bench": {k: bench[k] for k in ("name", "version", "count")},
        "categories": CATEGORY_NAMES,
        "tasks": bench["tasks"],
        "checked": checked_ids(),
        "rechecked": checked_ids("recheck"),
        "results": [{k: r[k] for k in ("model", "kind", "run_at", "complete", "summary")} |
                    {"answers": {x["id"]: {"answer": x["answer"], "reasoning": x["reasoning"], **x["mark"]} for x in r["replies"]}}
                    for r in results],
    }
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    out.mkdir(parents=True, exist_ok=True)
    path = out / "index.html"
    path.write_text(TEMPLATE.replace("__DATA__", blob), encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return path


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FinBench India: can AI do Indian finance correctly?</title>
<meta name="description" content="60 hand-checkable tasks on real Indian company filings and NSE prices. Scores AI models on maths, lakh/crore units, bonus adjustments, error spotting and knowing when to say no.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root{--ink:#15181D;--ink-2:#475467;--muted:#667085;--line:#E4E7EC;--canvas:#F6F7F9;--panel:#fff;--primary:#1570EF;--primary-soft:#EAF2FE;--mark:#FFD84D;--error:#B42318;--error-bg:#FEF3F2;--warn:#B54708;--warn-bg:#FFFAEB;--ok:#067647;--ok-bg:#ECFDF3}
*{box-sizing:border-box}
body{margin:0;background:var(--canvas);color:var(--ink);font:14px/1.5 "Instrument Sans",system-ui,-apple-system,"Segoe UI",sans-serif;font-variant-numeric:tabular-nums}
a{color:var(--primary)}
.wrap{max-width:1240px;margin:0 auto;padding:32px 24px 64px}
h1{font-size:28px;line-height:1.2;font-weight:600;margin:0 0 8px}
h2{font-size:20px;line-height:1.2;font-weight:600;margin:0}
.lede{font-size:16px;color:var(--ink-2);max-width:760px;margin:0}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:10px;margin-top:24px;overflow:hidden}
.panel-head{display:flex;justify-content:space-between;align-items:baseline;gap:16px;padding:16px 20px;border-bottom:1px solid var(--line);flex-wrap:wrap}
.panel-head p{margin:0;color:var(--muted);font-size:13px}
.kpis{display:grid;grid-template-columns:repeat(5,1fr)}
.kpi{padding:16px 20px;border-right:1px solid var(--line)}
.kpi:last-child{border-right:0}
.kpi b{display:block;font-size:28px;font-weight:600;line-height:1.2}
.kpi span{color:var(--muted);font-size:13px}
table{border-collapse:collapse;width:100%}
th,td{padding:10px 14px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{font-weight:500;color:var(--ink-2);font-size:13px;background:#FBFCFD;position:sticky;top:0}
td.n,th.n{text-align:right}
tr:last-child td{border-bottom:0}
.scroll{overflow-x:auto}
.bar{position:relative;display:inline-block;min-width:64px;text-align:right}
.bar i{position:absolute;left:0;top:2px;bottom:2px;background:var(--primary-soft);border-radius:3px;z-index:0}
.bar em{position:relative;font-style:normal;z-index:1;padding-left:6px}
.chip{display:inline-block;padding:1px 8px;border-radius:999px;font-size:12px;font-weight:500;white-space:nowrap}
.c-correct{background:var(--ok-bg);color:var(--ok)}
.c-wrong,.c-hallucinated{background:var(--error-bg);color:var(--error)}
.c-declined,.c-invalid{background:var(--warn-bg);color:var(--warn)}
.c-base{background:#F2F4F7;color:var(--ink-2)}
.filters{display:flex;gap:8px;flex-wrap:wrap;padding:12px 20px;border-bottom:1px solid var(--line)}
button.f{font:inherit;font-size:13px;border:1px solid var(--line);background:#fff;color:var(--ink);border-radius:6px;padding:5px 10px;cursor:pointer}
button.f:hover{background:var(--canvas)}
button.f[aria-pressed=true]{background:var(--primary-soft);border-color:var(--primary);color:var(--primary)}
button.f:focus-visible,tr.row:focus-visible{outline:2px solid var(--primary);outline-offset:2px}
tr.row{cursor:pointer}
tr.row:hover td{background:#FBFCFD}
tr.row[aria-selected=true] td{background:var(--primary-soft)}
.split{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr)}
.split>div{min-width:0}
.list{border-right:1px solid var(--line);max-height:720px;overflow:auto}
.detail{padding:20px;max-height:720px;overflow:auto}
.detail h3{font-size:16px;font-weight:600;margin:0 0 4px}
.detail .meta{color:var(--muted);font-size:13px;margin-bottom:16px}
.detail h4{font-size:13px;font-weight:500;color:var(--ink-2);margin:20px 0 6px}
.detail ul{margin:0;padding-left:18px}
.detail li{margin:2px 0}
.q{font-size:15px;white-space:pre-wrap}
.key{background:var(--canvas);border:1px solid var(--line);border-radius:6px;padding:10px 12px}
.key b{font-size:16px}
.ans{border-top:1px solid var(--line);padding:10px 0}
.ans:first-child{border-top:0}
.ans p{margin:4px 0 0;color:var(--ink-2)}
.empty{padding:32px 20px;color:var(--ink-2)}
.empty code,.cmd{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:13px;background:var(--canvas);border:1px solid var(--line);border-radius:6px;padding:2px 6px}
.cmd{display:block;padding:10px 12px;margin-top:8px;white-space:pre-wrap}
.muted{color:var(--muted)}
footer{margin-top:32px;color:var(--muted);font-size:13px}
@media (max-width:860px){.kpis{grid-template-columns:repeat(2,1fr)}.kpi:nth-child(even){border-right:0}.kpi:nth-child(-n+4){border-bottom:1px solid var(--line)}.split{grid-template-columns:1fr}.list{border-right:0;border-bottom:1px solid var(--line);max-height:420px}}
</style>
</head>
<body>
<div class="wrap">
  <h1>FinBench India</h1>
  <p class="lede">Can an AI model do Indian finance correctly? 60 tasks built only from real annual-report figures and NSE prices, with an answer key worked out in exact maths. Every answer shows its working and source.</p>

  <section class="panel" aria-label="Benchmark at a glance">
    <div class="kpis" id="kpis"></div>
  </section>

  <section class="panel">
    <div class="panel-head"><h2>Leaderboard</h2><p>Accuracy over all tasks. Hallucination: answered a question the facts could not support. No usable reply: broken or cut-off output.</p></div>
    <div class="scroll" id="board"></div>
  </section>

  <section class="panel">
    <div class="panel-head"><h2>Tasks</h2><p>Choose a task to see the facts given, the answer key, its working and every model's answer.</p></div>
    <div class="filters" id="filters" role="group" aria-label="Filter by category"></div>
    <div class="split">
      <div class="list"><table><thead><tr><th>Task</th><th>Category</th><th class="n">Key</th></tr></thead><tbody id="tasklist"></tbody></table></div>
      <div class="detail" id="detail" aria-live="polite"></div>
    </div>
  </section>

  <footer>Data: Infosys and TCS FY2024-25 consolidated annual reports; NSE bhavcopy closing prices and corporate actions. Not investment advice.
  Code and method: <a href="https://github.com/Alpha-analyst/finbench-india">github.com/Alpha-analyst/finbench-india</a>. MIT licence.</footer>
</div>
<script id="data" type="application/json">__DATA__</script>
<script>
const D = JSON.parse(document.getElementById('data').textContent);
const cats = D.categories, catKeys = Object.keys(cats);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const keyText = a => {
  if (a.type === 'abstain') return 'Decline';
  if (a.type === 'choice') return a.value === '0' ? 'No error' : 'Sentence ' + a.value;
  if (a.unit === '%' || a.unit === 'x') return a.value + a.unit;
  if (a.unit.startsWith('₹')) return '₹' + a.value + (a.unit.length > 1 ? ' ' + a.unit.slice(2) : '');
  return a.value + ' ' + a.unit;
};
const OUT = {correct:'Correct', wrong:'Wrong', hallucinated:'Hallucinated', declined:'Declined wrongly', invalid:'No usable reply'};
const chip = o => `<span class="chip c-${o}">${OUT[o] || o}</span>`;
const bar = v => `<span class="bar"><i style="width:${Math.max(0, Math.min(100, v))}%"></i><em>${v.toFixed(1)}%</em></span>`;
const companies = new Set(D.tasks.map(t => t.company)).size;

document.getElementById('kpis').innerHTML = [
  [D.bench.count, 'tasks'], [catKeys.length, 'skills tested'], [companies, 'NSE companies'],
  [`${D.rechecked.length}/${D.bench.count}`, 'answers re-checked against sources by AI'],
  [`${D.checked.length}/${D.bench.count}`, 'answers checked by a person'],
].map(([v, l]) => `<div class="kpi"><b>${v}</b><span>${l}</span></div>`).join('');

const models = D.results.filter(r => r.kind !== 'baseline'), bases = D.results.filter(r => r.kind === 'baseline');
function rowsFor(list) {
  return list.map((r, i) => `<tr><td>${r.kind === 'baseline' ? '' : i + 1}</td><td><b>${esc(r.model)}</b>${r.complete ? '' : ' <span class="muted">(partial run)</span>'}<br><span class="muted">${esc(r.run_at)}</span></td>
  <td>${r.kind === 'baseline' ? '<span class="chip c-base">Baseline</span>' : r.kind === 'local' ? 'Local' : 'API'}</td>
  <td class="n">${bar(r.summary.accuracy)}</td><td class="n">${r.summary.hallucination_rate.toFixed(1)}%</td><td class="n">${r.summary.over_caution_rate.toFixed(1)}%</td><td class="n">${r.summary.unusable_rate.toFixed(1)}%</td>
  ${catKeys.map(c => `<td class="n">${r.summary.categories[c] ? r.summary.categories[c].accuracy.toFixed(0) + '%' : '–'}</td>`).join('')}</tr>`).join('');
}
const head = `<thead><tr><th>#</th><th>Model</th><th>Runs on</th><th class="n">Accuracy</th><th class="n">Hallucination</th><th class="n">Over-caution</th><th class="n">No usable reply</th>${catKeys.map(c => `<th class="n">${cats[c]}</th>`).join('')}</tr></thead>`;
document.getElementById('board').innerHTML = (models.length ? '' :
  `<div class="empty"><b>No AI model has been scored yet.</b> Scores appear here only after a real run; nothing is estimated.
   Run a free local model with Ollama, then rebuild this page:<span class="cmd">finbench run ollama:qwen2.5:7b\nfinbench site</span></div>`) +
  `<table>${head}<tbody>${rowsFor(models)}${rowsFor(bases)}</tbody></table>` +
  (bases.length ? `<div class="empty" style="padding-top:12px" ><span class="muted">Baselines check the scorer: <b>reference</b> answers from the key (must score 100%); <b>abstain</b> declines everything (the score a model gets by refusing).</span></div>` : '');

let current = 'all', selected = null;
function renderFilters() {
  const n = c => c === 'all' ? D.tasks.length : D.tasks.filter(t => t.category === c).length;
  document.getElementById('filters').innerHTML = ['all', ...catKeys].map(c =>
    `<button class="f" data-c="${c}" aria-pressed="${c === current}">${c === 'all' ? 'All' : cats[c]} <span class="muted">${n(c)}</span></button>`).join('');
}
function renderList() {
  const list = D.tasks.filter(t => current === 'all' || t.category === current);
  document.getElementById('tasklist').innerHTML = list.map(t => `<tr class="row" tabindex="0" data-id="${esc(t.id)}" aria-selected="${t.id === selected}">
    <td><b>${esc(t.id)}</b><br><span class="muted">${esc(t.company)}</span></td><td>${cats[t.category]}</td><td class="n">${esc(keyText(t.answer))}</td></tr>`).join('');
  if (!list.some(t => t.id === selected) && list.length) show(list[0].id);
}
function show(id) {
  selected = id;
  const t = D.tasks.find(x => x.id === id);
  document.querySelectorAll('tr.row').forEach(r => r.setAttribute('aria-selected', r.dataset.id === id));
  const checked = D.checked.includes(id);
  const answers = D.results.map(r => {
    const a = r.answers[id];
    if (!a) return '';
    return `<div class="ans"><b>${esc(r.model)}</b> ${chip(a.outcome)} <span class="muted">answer: ${a.answer === null ? 'declined' : esc(a.answer)}</span>
      ${a.reasoning ? `<p>${esc(a.reasoning)}</p>` : ''}<p class="muted">${esc(a.detail)}</p></div>`;
  }).join('');
  document.getElementById('detail').innerHTML = `<h3>${esc(t.id)}</h3>
    <div class="meta">${cats[t.category]} · ${esc(t.skill)} · ${D.rechecked.includes(id) ? '<span class="chip c-correct">Re-checked against source by AI</span> ' : ''}${checked ? '<span class="chip c-correct">Checked by a person</span>' : '<span class="chip c-declined">Not yet checked by a person</span>'}</div>
    <div class="q">${esc(t.question)}</div>
    <h4>Facts given to the model</h4><ul>${t.facts.map(f => `<li>${esc(f)}</li>`).join('')}</ul>
    <h4>Answer key</h4><div class="key"><b>${esc(keyText(t.answer))}</b>${t.answer.tolerance ? ` <span class="muted">accepted within ±${esc(t.answer.tolerance)}</span>` : ''}<br>${esc(t.working)}</div>
    <h4>Sources</h4><ul>${t.sources.map(s => `<li>${esc(s)}</li>`).join('')}</ul>
    <h4>Model answers</h4>${answers || '<p class="muted">No runs yet.</p>'}`;
}
document.getElementById('filters').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  current = b.dataset.c; renderFilters(); renderList();
});
const tl = document.getElementById('tasklist');
tl.addEventListener('click', e => { const r = e.target.closest('tr.row'); if (r) show(r.dataset.id); });
tl.addEventListener('keydown', e => {
  const r = e.target.closest('tr.row'); if (!r) return;
  if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); show(r.dataset.id); }
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); const n = e.key === 'ArrowDown' ? r.nextElementSibling : r.previousElementSibling; if (n) { n.focus(); show(n.dataset.id); } }
});
renderFilters(); renderList();
</script>
</body>
</html>
"""
