import unittest

from regression import regressions


class RegressionTest(unittest.TestCase):
    def test_thresholds_and_missing_workloads(self):
        row = dict(name="draw", median_ns=100, allocs=1, buffer_copies=0)
        baseline = dict(target="local", rows=[row])
        current = dict(target="local", rows=[dict(row, median_ns=120, ck=123)])
        self.assertEqual(list(regressions(baseline, current)), [])
        current["rows"][0].update(median_ns=121, allocs=2, buffer_copies=1)
        self.assertEqual(len(list(regressions(baseline, current))), 3)
        current["rows"].clear()
        self.assertEqual(list(regressions(baseline, current)), ["draw missing"])
        with self.assertRaises(ValueError):
            list(regressions(baseline, dict(target="other", rows=[])))
