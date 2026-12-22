"""Runs a model over the task set and saves every reply, so any score can be traced to the raw answer."""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import time
from collections.abc import Callable
from pathlib import Path

from .models import Model
from .scoring import mark, summarise

ROOT = Path(__file__).resolve().parent.parent
TASKS_FILE = ROOT / "tasks" / "tasks.json"
RESULTS = ROOT / "results"


def load_tasks(path: Path = TASKS_FILE) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def slug(spec: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", spec).strip("_")


def run(model: Model, bench: dict | None = None, out_dir: Path = RESULTS, only: str | None = None,
        progress: Callable[[int, int, str, str], None] | None = None) -> dict:
    bench = bench or load_tasks()
    tasks = [t for t in bench["tasks"] if not only or t["category"] == only or t["id"] == only]
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{slug(model.spec)}.json"
    previous = {}
    if path.exists() and not model.is_baseline:            # resume: keep answers already given to unchanged tasks
        old = json.loads(path.read_text(encoding="utf-8"))
        if old.get("bench_version") == bench["version"]:
            previous = {r["id"]: r for r in old["replies"] if r["mark"]["outcome"] != "invalid"}
    kept = {} if model.is_baseline else dict(previous)     # answers to tasks outside `only` are never thrown away

    def save() -> dict:
        done = [t for t in bench["tasks"] if t["id"] in kept]
        replies = [kept[t["id"]] for t in done]
        result = {
            "model": model.spec,
            "kind": "baseline" if model.is_baseline else ("api" if model.kind == "api" else "local"),
            "bench": bench["name"], "bench_version": bench["version"],
            "run_at": dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M UTC"),
            "complete": len(done) == len(bench["tasks"]),
            "summary": summarise(done, {r["id"]: r["mark"] for r in replies}),
            "replies": replies,
        }
        path.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return result

    result, failures = None, 0
    delay = float(os.getenv("AI_API_DELAY", "0")) if model.kind == "api" else 0      # seconds between calls, for free-tier limits
    for i, t in enumerate(tasks, 1):
        if t["id"] not in previous:
            time.sleep(delay)
            rep = model.ask(t)
            if model.kind == "api" and rep.raw is None:    # quota or network, not the model's fault: leave unanswered
                failures += 1
                if progress:
                    progress(i, len(tasks), t["id"], "not reached")
                if failures == 3:
                    break                                  # run again later; answers so far are kept
                continue
            failures = 0
            kept[t["id"]] = {"id": t["id"], "answer": rep.answer, "reasoning": rep.reasoning, "raw": rep.raw,
                             "mark": mark(t, rep.answer, rep.error)}
            result = save()                                # after every answer, so an interrupted run can resume
        if progress:
            progress(i, len(tasks), t["id"], kept[t["id"]]["mark"]["outcome"])
    result = result or save()
    result["path"] = str(path)
    return result


def rescore(path: Path, bench: dict | None = None) -> dict:
    """Mark saved replies again, e.g. after a key correction, without asking the model."""
    bench = bench or load_tasks()
    by_id = {t["id"]: t for t in bench["tasks"]}
    res = json.loads(path.read_text(encoding="utf-8"))
    kept = [r for r in res["replies"] if r["id"] in by_id]
    for r in kept:
        if r["mark"]["outcome"] != "invalid":
            r["mark"] = mark(by_id[r["id"]], r["answer"])
    res["replies"] = kept
    res["summary"] = summarise([by_id[r["id"]] for r in kept], {r["id"]: r["mark"] for r in kept})
    res["bench_version"] = bench["version"]
    path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return res


def load_results(out_dir: Path = RESULTS) -> list[dict]:
    rows = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(out_dir.glob("*.json"))]
    rows = [r for r in rows if r["replies"]]               # a model that was never reached has no score
    return sorted(rows, key=lambda r: (r["kind"] == "baseline", -r["summary"]["accuracy"]))
