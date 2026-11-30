import json
import subprocess

import pytest

from gauntlet.cli import main
from gauntlet.replay import FIXTURE, replay_snapshot


def test_fixture_replay_and_what_if(tmp_path, capsys):
    output = tmp_path / "replay.json"
    assert main(["replay", "--fixture", "--kappa", "0.7", "--output", str(output)]) == 0
    report = json.loads(output.read_text())
    assert [flag["uid"] for flag in report["flags"]] == [0]
    assert report["flags"][0]["correlation"] == pytest.approx(1)
    assert report["baseline"]["consensus"][2:] == pytest.approx([0.2, 0.3, 0.5])
    assert report["what_if"]["consensus"][2:] == pytest.approx([0.2, 0.1, 0.5])
    assert "synthetic-fixture" in capsys.readouterr().out


def test_empty_reference_cannot_flag():
    snapshot = json.loads(FIXTURE.read_text())
    snapshot["previous_consensus"] = [0] * 5
    assert replay_snapshot(snapshot)["flags"] == []
    snapshot["uids"] = []
    with pytest.raises(ValueError, match="no neurons"):
        replay_snapshot(snapshot)


def test_network_failure_reports_offline_option(monkeypatch, capsys):
    def timeout(uid, deadline):
        raise subprocess.TimeoutExpired("bittensor", deadline)

    monkeypatch.setattr("gauntlet.cli.load_live", timeout)
    assert main(["replay", "--netuid", "1", "--timeout", "2"]) == 2
    assert "timed out after 2s" in capsys.readouterr().err
