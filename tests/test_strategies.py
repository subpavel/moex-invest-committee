import unittest
from strategies import analyze_daily, synthetic_bars
from committee import evaluate

class FakeModel:
    def __init__(self):self.calls=[]
    def ask(self,system,prompt):self.calls.append((system,prompt));return "test response"

class StrategyTests(unittest.TestCase):
    def test_breakout_signal(self):
        bars=synthetic_bars();r=analyze_daily(bars,synthetic=True)
        self.assertEqual(r["timeframe"],"1D")
        self.assertEqual([x["strategy_id"] for x in r["candidates"]],["breakout20"])
        self.assertTrue(r["candidates"][0]["synthetic"])
        self.assertEqual(r["candidates"][0]["indicators"]["prior_20d_high"], max(x["high"] for x in bars[-21:-1]))
    def test_no_signal_low_volume(self):
        bars=synthetic_bars();bars[-1]["volume"]=500
        self.assertEqual(analyze_daily(bars)["checks"]["breakout20"]["status"],"no_signal")
    def test_insufficient(self):
        self.assertEqual(analyze_daily(synthetic_bars()[:5])["checks"]["trend_pullback"]["status"],"insufficient_history")
    def test_invalid_data(self):
        bars=synthetic_bars();bars[-1]["high"]=float("nan")
        self.assertEqual(analyze_daily(bars)["checks"]["breakout20"]["status"],"invalid_data")
    def test_each_candidate_reviewed(self):
        model=FakeModel();r=evaluate({"mode":"swing","ticker":"SBER","question":"review"},model)
        self.assertEqual(len(r["signal_reviews"]),1)
        self.assertEqual(len(r["signal_reviews"][0]["reports"]),7)
        self.assertEqual(len(model.calls),8)
        self.assertTrue(all("breakout20" in prompt for _,prompt in model.calls))
        self.assertEqual(r["reports"],[])
if __name__=="__main__":unittest.main()
