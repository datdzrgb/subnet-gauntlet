"""Reward hooks for local simulation."""

from collections.abc import Callable, Sequence
from typing import Any

import numpy as np
from numpy.typing import ArrayLike

from .yuma import FloatArray

Reward = Callable[[Any, list[Any]], ArrayLike]


def adapt_template(get_rewards: Callable[..., ArrayLike], validator: Any) -> Reward:
    """Bind the template's standalone get_rewards(self, query, responses)."""
    def reward(query: Any, responses: list[Any]) -> ArrayLike:
        return get_rewards(validator, query=query, responses=responses)

    return reward


def evaluate(reward: Reward, query: Any, responses: Sequence[Any]) -> FloatArray:
    scores = np.asarray(reward(query, list(responses)), dtype=float)
    if scores.shape != (len(responses),) or not np.isfinite(scores).all() or np.any(scores < 0):
        raise ValueError("reward must return one finite, nonnegative score per response")
    return scores
