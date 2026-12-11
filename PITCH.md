# Subnet Gauntlet — pitch / written summary

Track 2: Developer Tools & Infrastructure, 2026 Bittensor Global Hackathon.
Synthetic seeded demo; no live subnet results claimed. Built with an AI
coding agent under the entrant's direction.

## Problem
A subnet incentive mechanism can look correct for honest miners and still
pay attackers. Colluding validators, sybil copies, weight copiers and lazy
validators exploit the gap between consensus and the subnet's own scoring
rule. Teams usually discover that gap after launch, when emission is real.

## Solution
Subnet Gauntlet is a standard-library Python adversarial testing framework.
It implements the core Yuma Consensus epoch locally — stake-weighted
kappa-majority clipping, ranks, trust, EMA bonds and dividends — then runs
named attacks against pluggable scoring mechanisms and reports exactly how
much emission each attack steals. One command, no wallet, chain, keys or
paid APIs: `python3 app.py` (also `--json` and a local web UI).

## Demo findings (synthetic, seeded)
- A cabal with 30% of stake boosting the worst miner is held to 3.2% by
  Yuma clipping.
- Five sybil copies of the best miner's output take 42.0% of emission under
  naive scoring — Yuma cannot see the outputs are identical.
- Naive dedup cuts copies to 8.8% but also drops the original miner from
  14.1% to 1.7%: the fix punishes the victim.
- First-seen credit keeps the original at 13.9% and copies at 0.0%, with the
  production caveat that it needs trustworthy timestamps.
8 unit tests pass, covering clipping, consensus, bonds, determinism and
bad input.

## Market
Every subnet team designing or changing an incentive mechanism, plus
validators and auditors who want a reproducible robustness check before a
mechanism change ships. Testing frameworks are an explicit Track 2 category,
and incentive-mechanism design is heavily weighted in judging because it is
the hard part of building a subnet.

## Go to market
Open source first: a small, dependency-free tool teams can run in minutes
and add their own mechanism to. Then a replay adapter for exported metagraph
weight matrices, an attack library that grows by contribution, and a CI gate
("fail the build if sybil share exceeds x%") so robustness becomes a release
check rather than a post-mortem. No revenue or users are claimed yet.

## Limitations
Simplified epoch (no liquid alpha, commit-reveal or emission pricing);
stylized attacks; synthetic data; first-seen needs trustworthy timestamps in
production. It is a testing tool, not proof that any live subnet is safe.

## Disclosure
Pre-existing public repo contained only a one-line README created during the
hackathon; all code was built during the hackathon with AI assistance under
the entrant's direction.
