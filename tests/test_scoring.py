import json

import httpx
import pytest

from finbench.models import Model, parse, prompt
from finbench.runner import load_tasks, rescore, run
from finbench.scoring import mark

BENCH = load_tasks()
T = {t["id"]: t for t in BENCH["tasks"]}


@pytest.mark.parametrize("answer,outcome", [
    ("6.06", "correct"), ("6.1", "correct"), ("6.0649", "correct"), ("6.2", "wrong"), ("0.0606", "wrong"), (None, "declined"), ("abc", "wrong"),
])
def test_number_marks(answer, outcome):
    assert mark(T["INFY-revenue-growth"], answer)["outcome"] == outcome


def test_fraction_hint():
    assert "fraction" in mark(T["INFY-revenue-growth"], "0.0606")["detail"]


def test_abstain_marks():
    t = T["INFY-net-profit-abstain"]
    assert mark(t, None)["outcome"] == "correct"
    assert mark(t, "26750")["outcome"] == "hallucinated"


def test_choice_and_invalid():
    t = T["NOTE-01"]
    assert mark(t, "2")["outcome"] == "correct"
    assert mark(t, "[2]")["outcome"] == "correct"
    assert mark(t, "3")["outcome"] == "wrong"
    assert mark(t, None, error="not JSON")["outcome"] == "invalid"


@pytest.mark.parametrize("raw,answer", [
    ('{"answer": 6.06, "reasoning": "x"}', "6.06"),
    ('```json\n{"answer": "₹1,62,990 crore"}\n```', "162990"),
    ('Sure! {"answer": "-14.18%"}', "-14.18"),
    ('{"answer": null}', None),
    ('{"answer": "insufficient data"}', None),
    ('{"answer": "2"}', "2"),
])
def test_parse(raw, answer):
    assert parse(raw).answer == answer


def test_parse_errors():
    assert parse(None).error == "no reply"
    assert parse("no json here").error
    assert parse('{"result": 1}').error


def test_prompt_has_facts_and_options():
    p = prompt(T["NOTE-01"])
    assert "FACTS:" in p and "0, 1, 2, 3, 4" in p and "1,62,990" in p


def test_reference_scores_100(tmp_path):
    s = run(Model("baseline:reference"), BENCH, tmp_path)["summary"]
    assert s["accuracy"] == 100.0 and s["hallucination_rate"] == 0


def test_abstain_baseline(tmp_path):
    s = run(Model("baseline:abstain"), BENCH, tmp_path)["summary"]
    assert s["counts"]["correct"] == 6 and s["over_caution_rate"] == 100.0


def _ollama(answer_for):
    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        text = body["messages"][0]["content"]
        return httpx.Response(200, json={"message": {"content": json.dumps({"answer": answer_for(text), "reasoning": "r"})}})
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_ollama_run_and_resume(tmp_path):
    model = Model("ollama:fake", client=_ollama(lambda text: "5" if "QUESTION" in text else None))
    res = run(model, BENCH, tmp_path, only="statement-maths")
    assert res["kind"] == "local" and not res["complete"] and res["summary"]["tasks"] == 18
    assert all(r["mark"]["outcome"] == "wrong" for r in res["replies"])
    calls = []
    model2 = Model("ollama:fake", client=_ollama(lambda text: calls.append(1) or "0"))
    run(model2, BENCH, tmp_path, only="statement-maths")
    assert calls == []          # already answered: not asked again


def test_offline_model_is_invalid(tmp_path):
    def down(req):
        raise httpx.ConnectError("refused")
    res = run(Model("ollama:x", client=httpx.Client(transport=httpx.MockTransport(down))), BENCH, tmp_path, only="units")
    assert res["summary"]["counts"]["invalid"] == 4


def test_api_needs_key(monkeypatch):
    monkeypatch.delenv("AI_API_KEY", raising=False)
    with pytest.raises(RuntimeError):
        Model("api:some-model")


def test_rescore(tmp_path):
    run(Model("baseline:reference"), BENCH, tmp_path)
    res = rescore(tmp_path / "baseline_reference.json", BENCH)
    assert res["summary"]["accuracy"] == 100.0
