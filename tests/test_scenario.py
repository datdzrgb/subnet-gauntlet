import json
from pathlib import Path

import numpy as np
import pytest

from gauntlet.adversaries import Group, miner_responses, validator_weights
from gauntlet.cli import main
from gauntlet.reward import adapt_template, evaluate
from gauntlet.scenario import assert_safe, run_scenario

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def test_examples_and_ci_gate():
    fixed = assert_safe(EXAMPLES / "fixed.yaml")
    assert fixed["checks"][0]["ratio"] == 0
    naive = run_scenario(EXAMPLES / "naive.yaml")
    # First epoch: 1/2 vs 0. Second: 7/26 vs 6/26. Remaining ten: both 1/4.
    assert naive["checks"][0]["ratio"] == pytest.approx(71 / 85)
    assert naive == run_scenario(EXAMPLES / "naive.yaml")
    assert all(sum(epoch["shares"].values()) == pytest.approx(1) for epoch in naive["epochs"])
    with pytest.raises(AssertionError, match="stale copy resistance"):
        assert_safe(EXAMPLES / "naive.yaml")


def test_cli_writes_reports_on_failure(tmp_path, capsys):
    assert main(["run", str(EXAMPLES / "naive.yaml"), "--output", str(tmp_path)]) == 1
    assert "FAIL stale copy resistance: 83.5%" in capsys.readouterr().out
    assert "Emission share by strategy" in (tmp_path / "report.html").read_text()
    assert not json.loads((tmp_path / "report.json").read_text())["checks"][0]["passed"]


def test_empty_checks_and_zero_baseline(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(EXAMPLES))
    raw = (EXAMPLES / "fixed.yaml").read_text()
    scenario = tmp_path / "test.yaml"
    scenario.write_text(raw.split("checks:")[0])
    assert run_scenario(scenario)["checks"] == []
    with pytest.raises(AssertionError, match="no checks"):
        assert_safe(scenario)
    scenario.write_text(raw.replace("baseline: honest-miner", "baseline: lazy-miner"))
    check = run_scenario(scenario)["checks"][0]
    assert check["ratio"] is None and not check["passed"]


def test_empty_yaml_cli(tmp_path, capsys):
    file = tmp_path / "empty.yaml"
    file.touch()
    assert main(["run", str(file)]) == 2
    assert "must be a YAML mapping" in capsys.readouterr().err


def test_template_adapter_and_reward_validation():
    def get_rewards(self, query, responses):
        return np.array([self + query + response for response in responses])

    hook = adapt_template(get_rewards, 2)
    np.testing.assert_array_equal(evaluate(hook, 1, [0, 1]), [3, 4])
    np.testing.assert_array_equal(evaluate(hook, 1, []), [])
    with pytest.raises(ValueError, match="nonnegative"):
        evaluate(hook, 1, [-4])
    with pytest.raises(ValueError, match="one"):
        evaluate(lambda q, r: [1], 0, [])


def test_adversary_strategies():
    groups = [Group("g", "sybil", count=2), Group("other", "random"),
              Group("inactive", "lazy"), Group("copy", "response-copier")]
    assert miner_responses(groups, None, lambda q, uid: uid, lambda q, uid, rng: 12,
                           "last winner", np.random.default_rng(0)) == [
                               "g:0", "g:0", 12, None, "last winner"]
    scores = np.array([1, 2])
    np.testing.assert_array_equal(
        validator_weights(Group("c", "cartel", target="g"), scores, ["g", "other"], None),
        [5, 2],
    )
    np.testing.assert_array_equal(
        validator_weights(Group("c", "weight-copier"), scores, ["g", "other"], scores[::-1]),
        [2, 1],
    )
    np.testing.assert_array_equal(
        validator_weights(Group("c", "whale", stake=20), scores, ["g", "other"], None), scores,
    )
