# Subnet Gauntlet

**Stress-test a Bittensor subnet's incentive mechanism against attackers
before mainnet does it for you.**

Track 2 (Tools and Infrastructure) entry for the 2026 Bittensor Global
Hackathon. Testing frameworks are an explicitly listed Track 2 category;
incentive-mechanism robustness is 30% of overall judging — this tool is
how a subnet team measures it.

## What it does
Implements the core Yuma Consensus epoch locally (stake-weighted
κ-majority clipping, ranks, trust, EMA bonds, dividends; per
https://www.bittensor.com/docs/internals/consensus), then runs named
attacks against a pluggable subnet scoring mechanism and reports how
much emission each attack steals:

- **Colluding validators** (cabal boosts the worst miner)
- **Sybil copies** (one output submitted by many UIDs)
- **Weight copier** and **lazy validator**

Mechanisms compared out of the box: `naive`, `dedup`, `first_seen`.
Demo finding (synthetic, seeded): Yuma clipping holds a 30%-stake cabal
to ~3.2% for its miner, but cannot see that sybil copies are one output —
naive scoring hands copies 42.0% of emission, naive dedup also punishes
the original miner (14.1% → 1.7%), first-seen credit keeps the original
at 13.9% and copies at 0%.

## Run
```bash
python3 app.py            # table
python3 app.py --json     # full results
python3 app.py --serve    # http://127.0.0.1:8766
python3 -m unittest discover -s tests
```
Python 3.10+, standard library only. No wallet, chain, keys, or paid APIs.

## Disclosure (hackathon rules)
- Pre-existing work: the public repo `datdzrgb/subnet-gauntlet` was created
  2026-11-30 (during the hackathon) containing only a one-line README.
  All code here was built during the hackathon.
- AI assistance: built with an AI coding agent under the entrant's direction.
  The hackathon page checked 2026-12-11 states no AI/authorship rule;
  disclosed here anyway.
- Demo data is synthetic and seeded. No live subnet results are claimed.

## Limitations / roadmap
Simplified epoch (no liquid alpha, commit-reveal, or emission pricing);
attacks are stylized; first-seen needs trustworthy timestamps in
production. Next: replay adapter for exported metagraph weight matrices,
more attacks (adaptive cabal, timing games), CI gate ("fail if sybil
share > x%"), richer report UI.

## License
MIT
