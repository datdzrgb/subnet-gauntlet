import sys, unittest
sys.path.insert(0, "workspace/goals/crypto-bounty-scouting/bittensor")
sys.path.insert(0, ".")
from gauntlet import *

class T(unittest.TestCase):
    def test_consensus_kappa(self):
        # 30% stake says 1.0, 70% says 0.1 -> kappa .5 consensus is 0.1
        self.assertAlmostEqual(consensus_weight([1.0,0.1],[0.3,0.7],0.5),0.1)
    def test_incentive_sums_1(self):
        r=yuma([[.6,.4],[.5,.5],[.1,.9]],[2,1,1]); self.assertAlmostEqual(sum(r["incentive"]),1)
        self.assertAlmostEqual(sum(r["dividends"]),1)
    def test_clipping_blunts_cabal(self):
        base=run_scenario("baseline"); cab=run_scenario("colluding_validators",cabal_stake=0.3)
        self.assertLess(cab["attacker_share"],0.15)  # far below 30% stake
    def test_majority_cabal_wins_more(self):
        a=run_scenario("colluding_validators",cabal_stake=0.3)["attacker_share"]
        b=run_scenario("colluding_validators",cabal_stake=0.7)["attacker_share"]
        self.assertGreater(b,a)
    def test_dedup_cuts_sybil(self):
        n=run_scenario("sybil_copies","naive")["attacker_share"]
        d=run_scenario("sybil_copies","dedup")["attacker_share"]
        self.assertLess(d,n/2)
    def test_deterministic(self):
        self.assertEqual(gauntlet(),gauntlet())
    def test_bad_input(self):
        with self.assertRaises(ValueError): yuma([[1,-1]],[1])
        with self.assertRaises(ValueError): run_scenario("nope")
    def test_bonds_ema(self):
        r1=yuma([[.8,.2],[.7,.3]],[1,1]); r2=yuma([[.2,.8],[.3,.7]],[1,1],bonds=r1["bonds"])
        self.assertAlmostEqual(sum(r2["incentive"]),1)
if __name__=="__main__": unittest.main()
