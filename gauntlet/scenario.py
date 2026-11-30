"""Declarative, seeded incentive experiments and regression gates."""

import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass
from importlib import import_module
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from .adversaries import MINERS, VALIDATORS, Group, miner_responses, validator_weights
from .reward import evaluate
from .yuma import LiquidAlpha, yuma_epoch


@dataclass(frozen=True)
class Check:
    name: str
    subject: str
    baseline: str
    max_ratio: float


def _hook(spec: str) -> Callable[..., Any]:
    module, separator, name = spec.partition(":")
    if not separator or not module or not name:
        raise ValueError("hooks must be written as module:function")
    hook = getattr(import_module(module), name)
    if not callable(hook):
        raise ValueError(f"{spec} is not callable")
    return hook


def _groups(items: list[dict], strategies: set[str]) -> list[Group]:
    groups = [Group(**item) for item in items]
    if not groups or any(
        not g.name or g.strategy not in strategies or type(g.count) is not int or g.count < 1
        or not np.isfinite(g.stake) or g.stake <= 0 or not np.isfinite(g.boost) or g.boost < 0
        for g in groups
    ):
        raise ValueError(f"invalid or empty groups; allowed strategies: {', '.join(sorted(strategies))}")
    return groups


def run_scenario(path: str | Path) -> dict:
    """Run trusted local Python hooks selected by a YAML scenario."""
    file = Path(path).resolve()
    sys.path.insert(0, str(file.parent))
    try:
        return _run(file)
    finally:
        sys.path.pop(0)


def _run(path: Path) -> dict:
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise ValueError("scenario must be a YAML mapping")
    count = config.get("epochs", 12)
    if type(count) is not int or count < 1:
        raise ValueError("epochs must be a positive integer")
    seed = config.get("seed", 0)
    rng = np.random.default_rng(seed)
    miners = _groups(config["miners"], MINERS)
    validators = _groups(config["validators"], VALIDATORS)
    miner_names = [g.name for g in miners for _ in range(g.count)]
    validator_names = [g.name for g in validators for _ in range(g.count)]
    stakes = [g.stake for g in validators for _ in range(g.count)]
    names = [g.name for g in miners + validators]
    if len(set(names)) != len(names):
        raise ValueError("group names must be unique")
    if any(g.strategy == "cartel" and g.target not in miner_names for g in validators):
        raise ValueError("a cartel must target an existing miner group")
    params = dict(config.get("yuma", {}))
    if "liquid_alpha" in params:
        params["liquid_alpha"] = LiquidAlpha(**params["liquid_alpha"])
    hooks = config["hooks"]
    query_fn, honest, random_response, reward = (
        _hook(hooks[name]) for name in ("query", "honest", "random", "reward")
    )
    miner_ids = tuple(f"{g.name}:{i}" for g in miners for i in range(g.count))
    epochs = []
    previous_best = previous_consensus = bonds = None
    for index in range(count):
        query = query_fn(index, miner_ids, rng)
        responses = miner_responses(miners, query, honest, random_response, previous_best, rng)
        scores = evaluate(reward, query, responses)
        weights = [
            validator_weights(g, scores, miner_names, previous_consensus)
            for g in validators for _ in range(g.count)
        ]
        result = yuma_epoch(weights, stakes, bonds, previous_consensus=previous_consensus, **params)
        bonds, previous_consensus = result.bonds, result.consensus
        best = int(np.argmax(result.incentive))
        previous_best = responses[best] if result.incentive[best] > 0 else None
        shares = dict.fromkeys(names, 0.0)
        for group, emission in zip(miner_names + validator_names,
                                   [*result.miner_emission, *result.validator_emission]):
            shares[group] += float(emission)
        epochs.append({"epoch": index + 1, "shares": shares})

    means = {name: sum(epoch["shares"][name] for epoch in epochs) / count for name in names}
    checks = []
    for item in config.get("checks", []):
        check = Check(**item)
        if check.subject not in means or check.baseline not in means:
            raise ValueError(f"check {check.name!r} references an unknown group")
        if not np.isfinite(check.max_ratio) or check.max_ratio < 0:
            raise ValueError(f"check {check.name!r} requires a finite, nonnegative max_ratio")
        baseline = means[check.baseline]
        ratio = means[check.subject] / baseline if baseline else None
        checks.append({**asdict(check), "ratio": ratio,
                       "passed": ratio is not None and ratio <= check.max_ratio})

    return {"name": str(config.get("name", path.stem)), "seed": seed,
            "groups": [asdict(g) | {"role": role}
                       for role, groups in (("miner", miners), ("validator", validators))
                       for g in groups],
            "epochs": epochs, "mean_shares": means, "checks": checks}


def assert_safe(path: str | Path) -> dict:
    """Use inside a pytest test; fail closed on no checks or a zero baseline."""
    report = run_scenario(path)
    failed = [check["name"] for check in report["checks"] if not check["passed"]]
    if not report["checks"]:
        raise AssertionError("scenario declares no checks")
    if failed:
        raise AssertionError(f"incentive checks failed: {', '.join(failed)}")
    return report
