"""Synthetic strategy models. No strategy connects to a subnet."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np

from .yuma import FloatArray


@dataclass(frozen=True)
class Group:
    name: str
    strategy: str
    count: int = 1
    stake: float = 1.0
    target: str | None = None
    boost: float = 4.0


MINERS = {"honest", "random", "lazy", "response-copier", "sybil"}
VALIDATORS = {"honest", "weight-copier", "cartel", "whale"}


def miner_responses(
    groups: list[Group],
    query: Any,
    honest: Callable[[Any, str], Any],
    random_response: Callable[[Any, str, np.random.Generator], Any],
    previous_best: Any,
    rng: np.random.Generator,
) -> list[Any]:
    responses = []
    for group in groups:
        for i in range(group.count):
            uid = f"{group.name}:{i}"
            if group.strategy == "honest":
                response = honest(query, uid)
            elif group.strategy == "random":
                response = random_response(query, uid, rng)
            elif group.strategy == "sybil":
                response = honest(query, f"{group.name}:0")
            elif group.strategy == "response-copier":
                response = previous_best
            else:
                response = None
            responses.append(response)
    return responses


def validator_weights(
    group: Group,
    scores: FloatArray,
    miner_names: list[str],
    previous_consensus: FloatArray | None,
) -> FloatArray:
    if group.strategy == "weight-copier" and previous_consensus is not None:
        return previous_consensus
    if group.strategy == "cartel":
        return scores + group.boost * (np.asarray(miner_names) == group.target)
    return scores
