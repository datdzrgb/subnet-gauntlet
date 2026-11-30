# Subnet Gauntlet

**Find out who gets paid before you launch.** Subnet Gauntlet tests Bittensor reward hooks against
synthetic adversaries, runs a local Yuma model, and turns unintended payouts into CI failures.
The local workflow needs no wallet, TAO, node, API key, or paid service.

Built during the **2026 Bittensor Global Hackathon**, Track 2: Developer Tools & Infrastructure.
See the [pitch](docs/pitch.md) and [demo](docs/demo.mp4).

## Quickstart

Python 3.10+; run from the repository root:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'

gauntlet run examples/naive.yaml --output out/naive   # expected exit 1
gauntlet run examples/fixed.yaml --output out/fixed   # expected exit 0
gauntlet replay --fixture --kappa 0.7 --output out/replay.json
```

Open `out/naive/report.html` and `out/fixed/report.html` in any browser. Reports are standalone
and include strategy share over time; JSON contains the same data for automation.
The naive run pays a stale copier **83.5%** of the honest group's average emission, above the
**25%** gate. Freshness scoring reduces that ratio to **0%** in the same scenario. The toy receipt
tests stale replay only; its hash is public and does not prove work or defend against adaptive
copiers that regenerate the receipt.

## Use your own reward hook

Copy `examples/fixed.yaml` and put local hooks alongside it, or use installed modules referenced
as `module:function`. Only run scenarios you trust: their hooks execute Python in your process.

| Hook | Contract |
| --- | --- |
| `query` | `(epoch: int, miner_ids: tuple[str, ...], rng) -> query`; epoch is zero-based |
| `honest` | `(query, miner_id: str) -> response` |
| `random` | `(query, miner_id: str, rng) -> response` |
| `reward` | `(query, responses: list) -> scores`; finite, nonnegative score per response, in order |

The [official subnet template](https://github.com/opentensor/bittensor-subnet-template/blob/539b77c30d60dea236ab1c48a3bde7f495caf516/template/validator/reward.py)
defines an unbound `get_rewards(self, query, responses) -> np.ndarray`. Bind it to a lightweight
validator context in your hook module (the template implementation does not use `self`):

```python
from gauntlet.reward import adapt_template
from template.validator.reward import get_rewards

reward = adapt_template(get_rewards, validator=None)
```

Use a stub that supplies any state required by your scorer; don't initialize a network validator
just to run a local test. Custom adapters may also handle missing responses (`None`).

### Strategies and CI

| Role | Strategy | Behavior |
| --- | --- | --- |
| Miner | `honest`, `random`, `lazy` | Honest hook, seeded random hook, or no response |
| Miner | `response-copier` | Resubmits last epoch's highest-incentive response |
| Miner | `sybil` | Shares the response of the first identity across a group of `count` clones |
| Validator | `honest`, `whale` | Reports reward scores; set a high `stake` for a whale |
| Validator | `weight-copier` | Reuses prior consensus after an honest bootstrap epoch |
| Validator | `cartel` | Adds `boost` to scores for every identity of the `target` miner group |

Checks compare the mean **total** emission of a named subject group to its baseline group, not
per-identity emissions. A zero baseline fails closed. The CLI exits 0 on no failing checks, 1
on gate failure after writing reports, and 2 on input or replay errors. In CI require at least one
gate with the pytest helper:

```python
from gauntlet.scenario import assert_safe

def test_incentive_regressions():
    assert_safe("examples/fixed.yaml")
```

## Finney replay

```sh
python -m pip install -e '.[replay]'
gauntlet replay --netuid 1 --save-snapshot out/netuid-1.json --kappa 0.7
gauntlet replay --snapshot out/netuid-1.json --alpha 0.25 --output out/netuid-1-report.json
```

The optional Bittensor SDK requests a full metagraph and hyperparameters at a pinned public
block. Reads never sign or submit any transaction. If transport fails the CLI exits with an
offline fallback command. The bundled fixture is intentionally synthetic, not a Finney capture.
The similarity signal compares nonconstant rows against the last published consensus on at
least three relevant columns. High correlation can reflect independent agreement; it is not
proof of copying. With Liquid Alpha enabled, fixed `--alpha` only applies to the EMA fallback.

## How it works and where it stops

`scenario.py` builds synthetic miner responses and validator rows. `yuma.py` normalizes stake and
rows, takes a stake-weighted column quantile (higher value on an exact stake tie), clips weights,
and distributes miner incentives and validator dividends. Legacy EMA uses stake-weighted bond
deltas; optional Yuma3 EMA uses weight targets and can take a Liquid Alpha sigmoid configuration.
The reference is [subtensor's epoch code](https://github.com/opentensor/subtensor/blob/24e1fc7b12ea7ce9d390925dac602ba961997824/pallets/subtensor/src/epoch/run_epoch.rs).
Enable Yuma3 with `yuma: {yuma3: true}` and optionally supply `liquid_alpha` with `low`, `high`
and `steepness`; the scenario supplies the prior consensus if present.

This is a floating-point model of the eligible-weight calculation, not a byte-for-byte runtime
emulator. It omits chain fixed-point rounding, coldkey/delegate splits, commit-reveal and
registration masks, owner exceptions, stake thresholds, and mechanism-specific payout policies.
Finney uses the default mechanism and replays the synced weights/bonds forward as a what-if;
it does not reproduce the already finalized payout. Scenarios are controlled experiments, not a
guarantee against real adversaries.

```sh
ruff check .
pytest -q
```

MIT licensed.
