# Subnet Gauntlet — Find out who gets paid before you launch

**2026 Bittensor Global Hackathon · Track 2: Developer Tools & Infrastructure**

Subnet builders can test whether a reward function scores a response correctly. But passing that
test doesn't tell them who will get paid once validators disagree, stale responses are replayed,
or many identities share one result. Subnet Gauntlet turns these questions into repeatable tests
that run locally before a subnet has a wallet or a deployment.

**What judges can reproduce.** Run the same seeded, 12-epoch experiment twice. A stale-response
copier earns 83.5% of the honest miner's average emission under naive scoring and fails the 25%
gate. Changing only the scoring hook to check request freshness lowers that ratio to 0% and the
gate passes. The CLI writes an HTML chart and JSON in both cases. Put the same gate in pytest to
catch regressions on your next pull request.

**Why Bittensor.** The experiment evaluates payouts after Yuma consensus and bond smoothing, not
just raw scores. Start with your official subnet template's `get_rewards` hook, then configure
sybils, validator cartels, weight followers, and stake concentration in YAML. A read-only SDK
replay can run a what-if on a Finney snapshot; the offline synthetic replay is deterministic and
requires no external connection.

**Go to market.** Start with subnet developers preparing to launch or changing live reward rules.
Share the starter scenario with subnet-template maintainers and builders in the Bittensor developer
community. Offer design partners help turning one real failure mode into a regression gate, then
publish reusable scenarios with permission. Measure adoption by how many teams keep a gate in CI
after onboarding. Keep the CLI and local reports free; if teams ask for ongoing support, offer
paid custom modeling and incentive reviews without making the local workflow depend on them.

**Boundaries.** The demo shows stale replay in a toy task, not comprehensive copy resistance.
The replay is a floating-point approximation, and a high-correlation flag is a lead for
investigation, not evidence of cheating. No wallet, stake, registration, or paid API is needed
to run the prototype.

**Demo:** [Video](demo.mp4) · **Reproduce:** [Quickstart](../README.md#quickstart)
