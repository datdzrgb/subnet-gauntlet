import numpy as np
import pytest

from gauntlet.yuma import LiquidAlpha, yuma_epoch


def test_clipping_and_rewards_by_hand():
    epoch = yuma_epoch([[9, 1], [1, 9]], [6, 4], alpha=1)
    np.testing.assert_allclose(epoch.consensus, [0.9, 0.1])
    np.testing.assert_allclose(epoch.clipped, [[0.9, 0.1], [0.1, 0.1]])
    np.testing.assert_allclose(epoch.incentive, [29 / 34, 5 / 34])
    np.testing.assert_allclose(epoch.bonds, [[27 / 29, 0.6], [2 / 29, 0.4]])
    np.testing.assert_allclose(epoch.dividends, [30 / 34, 4 / 34])
    np.testing.assert_allclose(epoch.miner_emission, [29 / 68, 5 / 68])
    np.testing.assert_allclose(epoch.validator_emission, [30 / 68, 4 / 68])


def test_equal_mass_chooses_upper_tie_and_ema_uses_previous_bonds():
    epoch = yuma_epoch([[1, 0], [0, 1]], [1, 1], [[0, 1], [1, 0]], alpha=0.25)
    np.testing.assert_allclose(epoch.consensus, [1, 1])
    np.testing.assert_allclose(epoch.bonds, [[0.25, 0.75], [0.75, 0.25]])


def test_yuma3_uses_unscaled_weights_for_bonds_and_stake_for_dividends():
    epoch = yuma_epoch([[1], [1]], [1, 3], [[1], [0.2]], alpha=0.5, yuma3=True)
    np.testing.assert_allclose(epoch.bonds, [[1], [0.6]])
    np.testing.assert_allclose(epoch.dividends, [1 / 2.8, 1.8 / 2.8])


def test_liquid_alpha_uses_sell_difference_and_previous_consensus():
    epoch = yuma_epoch([[1, 0]], [1], [[1, 0.5]], bonds_penalty=0,
                       liquid_alpha=LiquidAlpha(0.2, 0.8, 1200), previous_consensus=[1, 0])
    # Selling a bond with difference exactly 0.5 uses (0.2 + 0.8) / 2.
    np.testing.assert_allclose(epoch.bonds, [[1, 0.25]])


def test_empty_votes_fall_back_to_stake():
    epoch = yuma_epoch([[0], [0]], [3, 1])
    np.testing.assert_allclose(epoch.miner_emission, [0])
    np.testing.assert_allclose(epoch.validator_emission, [0.75, 0.25])
    empty = yuma_epoch(np.empty((0, 4)), [])
    np.testing.assert_array_equal(empty.miner_emission, np.zeros(4))


@pytest.mark.parametrize("weights,stake,settings", [
    ([[1]], [1, 2], {}),
    ([[np.nan]], [1], {}),
    ([[1]], [1], {"alpha": 1.2}),
    ([[1]], [1], {"previous_bonds": [[1, 0]]}),
    ([[1]], [1], {"liquid_alpha": LiquidAlpha(0.8, 0.2)}),
])
def test_invalid_inputs(weights, stake, settings):
    with pytest.raises(ValueError):
        yuma_epoch(weights, stake, **settings)
