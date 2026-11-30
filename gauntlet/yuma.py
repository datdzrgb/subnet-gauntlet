"""Floating-point Yuma model for already eligible validator–miner edges."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class LiquidAlpha:
    low: float = 0.1
    high: float = 0.9
    steepness: float = 1000.0


@dataclass(frozen=True)
class YumaResult:
    consensus: FloatArray
    clipped: FloatArray
    incentive: FloatArray
    dividends: FloatArray
    bonds: FloatArray
    miner_emission: FloatArray
    validator_emission: FloatArray


def normalize(values: FloatArray, axis: int | None = None) -> FloatArray:
    total = values.sum(axis=axis, keepdims=True)
    return np.divide(values, total, out=np.zeros_like(values), where=total != 0)


def _nonnegative(values: ArrayLike, name: str) -> FloatArray:
    array = np.asarray(values, dtype=float)
    if not np.isfinite(array).all() or np.any(array < 0):
        raise ValueError(f"{name} must contain finite, nonnegative values")
    return array


def _consensus(weights: FloatArray, stake: FloatArray, kappa: float) -> FloatArray:
    voted = weights[stake > 0]
    if not len(voted):
        return np.zeros(weights.shape[1])
    order = np.argsort(voted, axis=0)
    mass = np.cumsum(stake[stake > 0][order], axis=0)
    indices = np.minimum((mass <= 1 - kappa).sum(axis=0), len(voted) - 1)
    return np.take_along_axis(voted, order, axis=0)[indices, np.arange(weights.shape[1])]


def yuma_epoch(
    weights: ArrayLike,
    stake: ArrayLike,
    previous_bonds: ArrayLike | None = None,
    *,
    kappa: float = 0.5,
    alpha: float = 0.1,
    bonds_penalty: float = 1.0,
    yuma3: bool = False,
    liquid_alpha: LiquidAlpha | None = None,
    previous_consensus: ArrayLike | None = None,
) -> YumaResult:
    """Run one epoch. Alpha is the fraction of new bonds, not retention."""
    w = _nonnegative(weights, "weights")
    s = _nonnegative(stake, "stake")
    if w.ndim != 2 or s.shape != (w.shape[0],):
        raise ValueError("weights must be a matrix with one stake per row")
    if not (0 < kappa <= 1 and 0 <= alpha <= 1 and 0 <= bonds_penalty <= 1):
        raise ValueError("expected 0 < kappa <= 1 and alpha/bonds_penalty in [0, 1]")
    old = np.zeros_like(w) if previous_bonds is None else _nonnegative(previous_bonds, "bonds")
    if old.shape != w.shape:
        raise ValueError("previous bonds must have the same shape as weights")

    w, s = normalize(w, axis=1), normalize(s)
    consensus = _consensus(w, s, kappa)
    clipped = np.minimum(w, consensus)
    incentive = normalize(s @ clipped)
    target = (1 - bonds_penalty) * w + bonds_penalty * clipped
    rate = alpha
    if yuma3 or liquid_alpha is not None:
        if liquid_alpha is not None:
            low, high, steepness = liquid_alpha.low, liquid_alpha.high, liquid_alpha.steepness
            if not (0 <= low <= high <= 1 and np.isfinite(steepness) and steepness > 0):
                raise ValueError("liquid alpha requires 0 <= low <= high <= 1 and steepness > 0")
            reference = (consensus if previous_consensus is None
                         else _nonnegative(previous_consensus, "previous consensus"))
            if reference.shape != consensus.shape:
                raise ValueError("previous consensus must have one value per column")
            if np.any(reference):
                difference = np.where(target >= old, target - reference, old - target)
                exponent = steepness / 100 * (np.clip(difference, 0, 1) - 0.5)
                rate = low + (high - low) / (1 + np.exp(-np.clip(exponent, -700, 700)))
        bonds = rate * target + (1 - rate) * old
        dividends = normalize((normalize(bonds, axis=0) @ incentive) * s)
    else:
        delta = normalize(target * s[:, None], axis=0)
        bonds = normalize(rate * delta + (1 - rate) * normalize(old, axis=0), axis=0)
        dividends = normalize(bonds @ incentive)

    total = incentive.sum() + dividends.sum()
    miner_emission = incentive / total if total else incentive
    validator_emission = dividends / total if total else s
    return YumaResult(consensus, clipped, incentive, dividends, bonds, miner_emission,
                      validator_emission)
