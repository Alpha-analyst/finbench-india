"""finbench: command line.

    finbench tasks                       list the tasks and their answer keys
    finbench run ollama:qwen2.5:7b       score a model (also local:<model>, api:<model>, baseline:reference, baseline:abstain)
    finbench rescore                     mark saved replies again after a key change
    finbench site                        rebuild docs/index.html from results/
    finbench build                       regenerate tasks from data/
"""
from __future__ import annotations

import argparse
import sys

from . import build as build_mod
from . import site
from .models import Model
from .runner import RESULTS, load_tasks, rescore, run


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="finbench", description="FinBench India: score AI models on real Indian finance tasks.")
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tasks", help="list tasks")
    t.add_argument("--category")
    r = sub.add_parser("run", help="score a model")
    r.add_argument("model", help="ollama:<model> | local:<model> | api:<model> | baseline:reference | baseline:abstain")
    r.add_argument("--only", help="one category or task id")
    sub.add_parser("rescore", help="re-mark saved results")
    sub.add_parser("site", help="rebuild the results page")
    sub.add_parser("build", help="regenerate tasks from data/")
    a = p.parse_args(argv)

    if a.cmd == "build":
        build_mod.main()
    elif a.cmd == "tasks":
        for task in load_tasks()["tasks"]:
            if a.category and task["category"] != a.category:
                continue
            k = task["answer"]
            shown = "DECLINE" if k["type"] == "abstain" else f"{k['value']} {k.get('unit', '')}"
            print(f"{task['id']:38} {task['category']:18} {shown}")
    elif a.cmd == "run":
        try:
            model = Model(a.model)
        except (RuntimeError, ValueError) as e:
            print(f"error: {e}", file=sys.stderr)
            return 2

        def progress(i: int, n: int, tid: str, outcome: str) -> None:
            print(f"[{i:>2}/{n}] {tid:38} {outcome}", flush=True)

        res = run(model, only=a.only, progress=progress)
        s = res["summary"]
        if not res["complete"] and not a.only:
            print(f"\nPartial run: {s['tasks']} tasks answered. Run the same command again to finish it.", file=sys.stderr)
        if s["counts"]["invalid"] == s["tasks"]:
            print("\nNo usable replies. Is the model running? (Ollama: `ollama serve` and `ollama pull <model>`)", file=sys.stderr)
        print(f"\n{model.spec}: accuracy {s['accuracy']}%  hallucination {s['hallucination_rate']}%  "
              f"over-caution {s['over_caution_rate']}%\nsaved to {res['path']}")
    elif a.cmd == "rescore":
        for path in sorted(RESULTS.glob("*.json")):
            res = rescore(path)
            print(f"{res['model']}: {res['summary']['accuracy']}%")
    elif a.cmd == "site":
        print(f"wrote {site.build()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
