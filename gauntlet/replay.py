"""Read-only replay from a pinned Finney metagraph block or a local snapshot."""

import json
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np

from .yuma import LiquidAlpha, normalize, yuma_epoch

FIXTURE = Path(__file__).with_name("sample_snapshot.json")
DISCLAIMER = (
    "Approximate next-epoch what-if, not historical payout parity. "
    "Recent-registration, owner exceptions, stake thresholds and commit-reveal masks "
    "are not reconstructed. Correlation is not evidence of copying."
)


def fetch_live(netuid: int) -> dict:
    """Executed in a bounded subprocess so SDK transport retries cannot hang the CLI."""
    import bittensor as bt

    with bt.Subtensor(network="finney") as chain:
        block = chain.get_current_block()
        graph = chain.metagraph(netuid, lite=False, block=block)
        if not len(graph.uids):
            raise ValueError(f"Finney netuid {netuid} has no neurons at block {block}")
        hp = chain.get_subnet_hyperparameters(netuid, block=block)
        if hp is None:
            raise ValueError(f"Finney netuid {netuid} has no hyperparameters at block {block}")
        penalty = chain.get_hyperparameter("BondsPenalty", netuid, block=block)
        yuma3 = chain.get_hyperparameter("Yuma3On", netuid, block=block)
        raw_bonds = np.asarray(graph.B, dtype=float)
        cutoff = hp.activity_cutoff
        active = (np.asarray(graph.active, dtype=bool) if cutoff is None
                  else block - np.asarray(graph.last_update) <= cutoff)
        params = {
            "kappa": hp.kappa / 65535 if hp.kappa else 0.5,
            "alpha": 1 - hp.bonds_moving_avg / 1_000_000 if hp.bonds_moving_avg is not None else 0.1,
            "bonds_penalty": float(penalty) / 65535 if penalty is not None else 1.0,
            "yuma3": bool(yuma3),
        }
        if hp.liquid_alpha_enabled and hp.alpha_low is not None and hp.alpha_high is not None:
            steepness = hp.alpha_sigmoid_steepness or 1000
            params["liquid_alpha"] = asdict(
                LiquidAlpha(hp.alpha_low / 65535, hp.alpha_high / 65535, steepness)
            )
        return {
            "source": "finney",
            "netuid": netuid,
            "block": block,
            "uids": np.asarray(graph.uids).tolist(),
            "weights": np.asarray(graph.W).tolist(),
            "bonds": (raw_bonds / 65535).tolist(),
            "stake": np.asarray(graph.S).tolist(),
            "eligible": (np.asarray(graph.validator_permit, dtype=bool) & active).tolist(),
            "previous_consensus": np.asarray(graph.C).tolist(),
            "parameters": params,
        }


def load_live(netuid: int, timeout: float) -> dict:
    process = subprocess.run(
        [sys.executable, "-m", "gauntlet.replay", str(netuid)],
        capture_output=True, text=True, timeout=timeout, check=True,
    )
    return json.loads(process.stdout)


def replay_snapshot(snapshot: dict, *, threshold: float = 0.995, **overrides: float) -> dict:
    if not 0 < threshold <= 1:
        raise ValueError("correlation threshold must be in (0, 1]")
    uids = snapshot["uids"]
    w = np.asarray(snapshot["weights"], dtype=float).copy()
    bonds = np.asarray(snapshot["bonds"], dtype=float).copy()
    stake = np.asarray(snapshot["stake"], dtype=float)
    eligible = np.asarray(snapshot["eligible"], dtype=bool)
    previous = np.asarray(snapshot["previous_consensus"], dtype=float)
    n = len(uids)
    if not n:
        raise ValueError("snapshot has no neurons")
    if w.shape != (n, n) or bonds.shape != w.shape or any(
        array.shape != (n,) for array in (stake, eligible, previous)
    ):
        raise ValueError("snapshot arrays must align to uids")
    if not np.isfinite(previous).all() or np.any(previous < 0):
        raise ValueError("previous consensus must be finite and nonnegative")
    w[~eligible] = 0
    bonds[~eligible] = 0
    stake = np.where(eligible, stake, 0)
    np.fill_diagonal(w, 0)

    # Ignore inactive columns in both vectors and omit constant/undersized comparisons.
    flags = []
    for i, row in enumerate(normalize(w, axis=1)):
        if not eligible[i] or stake[i] <= 0:
            continue
        mask = ((row > 0) | (previous > 0)) & (np.arange(n) != i)
        x, y = row[mask], previous[mask]
        if len(x) < 3 or not np.ptp(x) or not np.ptp(y):
            continue
        similarity = float(np.clip(np.corrcoef(x, y)[0, 1], -1, 1))
        if similarity >= threshold:
            flags.append({"uid": uids[i], "correlation": similarity, "compared_columns": len(x)})

    params = {"kappa": 0.5, "alpha": 0.1, "bonds_penalty": 1.0, "yuma3": False}
    params.update(snapshot.get("parameters", {}))

    def run(settings: dict) -> dict:
        settings = settings.copy()
        if "liquid_alpha" in settings:
            settings["liquid_alpha"] = LiquidAlpha(**settings["liquid_alpha"])
        result = yuma_epoch(w, stake, bonds, previous_consensus=previous, **settings)
        return {"consensus": result.consensus.tolist(),
                "miner_emission": result.miner_emission.tolist(),
                "validator_emission": result.validator_emission.tolist()}

    baseline = run(params)
    what_if = run(params | overrides) if overrides else None
    return {
        "source": snapshot["source"], "netuid": snapshot["netuid"], "block": snapshot["block"],
        "uids": uids, "threshold": threshold, "flags": flags, "parameters": params,
        "baseline": baseline, "overrides": overrides, "what_if": what_if, "notes": DISCLAIMER,
    }


if __name__ == "__main__":
    print(json.dumps(fetch_live(int(sys.argv[1])), allow_nan=False))
