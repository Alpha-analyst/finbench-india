from finbench import site
from finbench.cli import main


def test_site_builds(tmp_path):
    html = site.build(tmp_path).read_text(encoding="utf-8")
    assert "FinBench India" in html and "NOTE-01" in html and "</script>" in html
    assert html.count("<script") == 2          # embedded data cannot close the script tag early


def test_cli_tasks(capsys):
    assert main(["tasks", "--category", "units"]) == 0
    assert capsys.readouterr().out.count("\n") == 4


def test_cli_bad_model(capsys):
    assert main(["run", "nonsense"]) == 2
