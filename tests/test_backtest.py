import unittest

from pipeline.backtest import metrics


class MetricsTests(unittest.TestCase):
    def test_perfect_and_coinflip(self):
        perfect = [{"margin": 10, "pred": 10, "p": 0.999}, {"margin": -4, "pred": -4, "p": 0.001}]
        m = metrics(perfect)
        self.assertEqual(m["mae"], 0)
        self.assertEqual(m["accuracy"], 1.0)
        self.assertLess(m["log_loss"], 0.01)
        coin = [{"margin": 5, "pred": 0, "p": 0.5}, {"margin": -5, "pred": 0, "p": 0.5}]
        self.assertAlmostEqual(metrics(coin)["brier"], 0.25)
        self.assertAlmostEqual(metrics(coin)["log_loss"], 0.6931, places=3)


if __name__ == "__main__":
    unittest.main()
