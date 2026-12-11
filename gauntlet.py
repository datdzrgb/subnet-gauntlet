"""Subnet Gauntlet: adversarial stress tests for Bittensor incentive designs.

Stdlib-only local simulator. It implements the core Yuma Consensus epoch
(stake-weighted kappa-majority clipping, ranks, trust, bonds, dividends)
as documented at https://www.bittensor.com/docs/internals/consensus ,
then runs named attacks against a subnet scoring mechanism and reports
how much emission each attack steals. All demo data is synthetic and
seeded; nothing here talks to a chain, wallet, or paid API.
"""
from __future__ import annotations
import math, random, statistics
from dataclasses import dataclass, field

def normalize(v):
    s = sum(v)
    return [x / s for x in v] if s > 0 else [0.0] * len(v)

def consensus_weight(weights_col, stakes, kappa=0.5):
    """Largest w such that >= kappa of stake set weight >= w."""
    if not 0 < kappa <= 1: raise ValueError("kappa in (0,1]")
    order = sorted(range(len(stakes)), key=lambda i: -weights_col[i])
    cum = 0.0
    for i in order:
        cum += stakes[i]
        if cum >= kappa - 1e-12: return weights_col[i]
    return weights_col[order[-1]]

def yuma(W, stakes, kappa=0.5, beta=0.5, alpha=0.1, bonds=None):
    """One Yuma epoch. W[i][j] validator i weight on miner j (rows ~sum 1)."""
    if not W or not W[0]: raise ValueError("empty weight matrix")
    if len(W) != len(stakes) or any(len(r) != len(W[0]) for r in W):
        raise ValueError("shape mismatch")
    if any(x < 0 or not math.isfinite(x) for r in W for x in r):
        raise ValueError("weights must be finite and >= 0")
    S = normalize(list(stakes)); n, m = len(W), len(W[0])
    prerank = [sum(S[i] * W[i][j] for i in range(n)) for j in range(m)]
    cons = [consensus_weight([W[i][j] for i in range(n)], S, kappa) for j in range(m)]
    clipped = [[min(W[i][j], cons[j]) for j in range(m)] for i in range(n)]
    rank = [sum(S[i] * clipped[i][j] for i in range(n)) for j in range(m)]
    incentive = normalize(rank)
    trust = [rank[j] / prerank[j] if prerank[j] > 0 else 0.0 for j in range(m)]
    vtrust = [sum(clipped[i]) for i in range(n)]
    penalized = [[(1-beta)*W[i][j] + beta*clipped[i][j] for j in range(m)] for i in range(n)]
    delta = [[0.0]*m for _ in range(n)]
    for j in range(m):
        col = normalize([S[i]*penalized[i][j] for i in range(n)])
        for i in range(n): delta[i][j] = col[i]
    if bonds is None: bonds = delta
    else: bonds = [[alpha*delta[i][j] + (1-alpha)*bonds[i][j] for j in range(m)] for i in range(n)]
    dividends = normalize([sum(bonds[i][j]*incentive[j] for j in range(m)) for i in range(n)])
    return dict(consensus=cons, clipped=clipped, prerank=prerank, rank=rank,
                incentive=incentive, trust=trust, vtrust=vtrust,
                bonds=bonds, dividends=dividends)

@dataclass
class Miner:
    name: str; quality: float; output_id: str = ""; latency: float = 1.0
    def __post_init__(self): self.output_id = self.output_id or self.name

def score_miners(miners, mechanism="naive"):
    """Subnet scoring mechanisms under test. Returns raw scores."""
    if mechanism == "naive":
        return [m.quality for m in miners]
    if mechanism == "dedup":
        counts = {}
        for m in miners: counts[m.output_id] = counts.get(m.output_id, 0) + 1
        # Identical outputs split one output's credit, with a small extra penalty.
        return [m.quality / counts[m.output_id] ** 1.2 for m in miners]
    if mechanism == "first_seen":
        # Earliest submitter of an output keeps credit; later copies get ~0.
        seen = set()
        order = sorted(range(len(miners)), key=lambda i: (miners[i].latency, i))
        scores = [0.0]*len(miners)
        for i in order:
            if miners[i].output_id not in seen:
                seen.add(miners[i].output_id); scores[i] = miners[i].quality
        return scores
    if mechanism == "dedup_latency":
        base = score_miners(miners, "dedup")
        return [s / (1 + 0.25 * max(0.0, m.latency - 1)) for s, m in zip(base, miners)]
    raise ValueError(f"unknown mechanism {mechanism}")

def honest_weights(scores, n_validators, rng, noise=0.08):
    rows = []
    for _ in range(n_validators):
        rows.append(normalize([max(0.0, s * (1 + rng.gauss(0, noise))) for s in scores]))
    return rows

def pearson(a, b):
    if statistics.pstdev(a) == 0 or statistics.pstdev(b) == 0: return 0.0
    ma, mb = statistics.mean(a), statistics.mean(b)
    return sum((x-ma)*(y-mb) for x, y in zip(a, b)) / math.sqrt(
        sum((x-ma)**2 for x in a) * sum((y-mb)**2 for y in b))

def default_miners():
    q = [1.0, .92, .85, .78, .70, .62, .55, .47, .38, .30, .22, .15]
    return [Miner(f"miner-{i}", x) for i, x in enumerate(q)]

def run_scenario(name, mechanism="naive", seed=7, kappa=0.5, cabal_stake=0.3):
    rng = random.Random(seed)
    miners = default_miners(); attackers = []
    stakes = [1.0] * 8
    if name == "sybil_copies":
        # Five copies of the best miner's output, no new work.
        miners += [Miner(f"sybil-{i}", 1.0, output_id="miner-0", latency=1.4) for i in range(5)]
        attackers = list(range(12, 17))
    scores = score_miners(miners, mechanism)
    W = honest_weights(scores, 8, rng)
    if name == "colluding_validators":
        # Cabal validators put everything on the worst miner.
        attackers = [11]
        stakes = [ (1-cabal_stake)/6 ]*6 + [cabal_stake/2]*2
        for i in (6, 7): W[i] = [0.0]*11 + [1.0]
    elif name == "weight_copier":
        # One validator copies last epoch's consensus instead of evaluating;
        # modeled as copying honest row 0 with quality having since shifted.
        W[7] = list(W[0])
    elif name == "lazy_validator":
        W[7] = normalize([1.0]*len(miners))
    elif name not in ("baseline", "sybil_copies"):
        raise ValueError(name)
    r = yuma(W, stakes, kappa=kappa)
    return dict(scenario=name, mechanism=mechanism, synthetic=True,
        miners=[m.name for m in miners], incentive=r["incentive"],
        attacker_share=sum(r["incentive"][i] for i in attackers),
        quality_correlation=pearson([m.quality for m in miners], r["incentive"]),
        vtrust=r["vtrust"], dividends=r["dividends"], trust=r["trust"])

def gauntlet(mechanism="naive", seed=7):
    names = ["baseline", "colluding_validators", "sybil_copies", "weight_copier", "lazy_validator"]
    out = [run_scenario(n, mechanism, seed) for n in names]
    base = out[0]
    for r in out:
        r["honest_top_share"] = r["incentive"][0]
        r["top_miner_loss_vs_baseline"] = base["incentive"][0] - r["incentive"][0]
    return out

def compare_mechanisms(seed=7):
    return {m: gauntlet(m, seed) for m in ("naive", "dedup", "first_seen")}
