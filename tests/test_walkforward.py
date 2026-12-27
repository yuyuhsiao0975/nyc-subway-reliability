"""Tests for chronological splits, censoring and published walk-forward scores."""

import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from src.analyze import sample
from src.profiles import DAYS, REPORTS
from src.walkforward import (
    FEATURES,
    GATES,
    accounting,
    evaluate,
    passes,
    score_policy,
    score_predictions,
    split,
)


class WalkRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = sample()

    def test_expanding_windows_and_minute_grid(self):
        observed_dates = []
        for i, (history, test) in enumerate(split(self.df)):
            self.assertEqual(len(history), (56 + 14 * i) * 960)
            self.assertLess(history.date.max(), test.date.min())
            self.assertEqual(len(test), 14 * 960)
            observed_dates.extend(test.date.unique())
        self.assertEqual(observed_dates, DAYS[56:])
        corrupted = self.df.copy()
        corrupted.loc[0, "minute"] = 1320
        with self.assertRaises(ValueError):
            next(split(corrupted))

    def test_future_outcomes_cannot_move_first_fold_plans(self):
        history, test = next(split(self.df))
        modified = test.assign(local=99999, via45=99999, wait=99999, at96wait=99999)

        def check_inputs(past, strategy, predictors):
            self.assertLess(past.date.max(), test.date.min())
            self.assertEqual(predictors.columns.tolist(), ["minute", "dow", "weekend"])
            pd.testing.assert_frame_equal(predictors, test[FEATURES])
            return np.full((len(predictors), 3), 900.0)

        def first_window(future):
            with patch("src.walkforward.split", return_value=[(history, future)]):
                with patch("src.walkforward.boosted", side_effect=check_inputs):
                    return evaluate(self.df)

        a, b = first_window(test), first_window(modified)
        self.assertEqual(a["walk_cells"], b["walk_cells"])
        for report in ("walk_scores", "walk_policy"):
            for old, new in zip(a[report], b[report]):
                self.assertEqual(old["issued"], new["issued"])
                self.assertEqual(old["mean_planned_min"], new["mean_planned_min"])
                self.assertEqual(new["on_time"], 0)

    def test_gate_inclusive_boundaries(self):
        for gate in GATES[1:]:
            self.assertTrue(passes(gate, int(gate), 100, 20))
            self.assertFalse(passes(gate, int(gate) - 1, 100, 20))
            self.assertFalse(passes(gate, 100, 100, 19))
        self.assertFalse(passes("raw", 0, 100, 0))

    def test_gate_uses_departure_hour_without_fallback(self):
        test = pd.DataFrame(
            {"date": ["A", "A"], "minute": [479, 480], "local": [10, 600]}
        )
        profile = {(0, 7): [540] * 3, (0, 8): [600] * 3}
        counts = {(0, 7): (100, 100, 20), (0, 8): (89, 100, 20)}
        rows = list(score_policy(test, "local", 0, profile, counts, {}, [490]))
        self.assertEqual([r["issued"] for r in rows[:4]], [1, 1, 0, 0])
        self.assertEqual(rows[0]["mean_planned_min"], 10)
        self.assertEqual(rows[0]["on_time"], 1)
        self.assertIsNone(rows[2]["lower"])
        missing = next(score_policy(test, "local", 0, {}, {}, {}, [490]))
        self.assertEqual((missing["abstained"], missing["unknown"]), (1, 0))

    def test_bounds_and_pinball(self):
        stats = accounting(
            np.array(["a", "a", "b", "c"]),
            np.array([60, 61, np.nan, 90]),
            np.array([60, 60, 60, np.nan]),
            0.8,
        )
        self.assertEqual(
            (stats["abstained"], stats["unknown"], stats["resolved"]), (1, 1, 2)
        )
        self.assertEqual(
            (stats["lower"], stats["coverage"], stats["upper"]), (1 / 3, 0.5, 2 / 3)
        )
        self.assertAlmostEqual(stats["gap_pp"], -30)
        self.assertEqual(stats["completeness"], 2 / 3)
        self.assertEqual(stats["abstention_rate"], 0.25)
        self.assertEqual((stats["issued_dates"], stats["eligible_dates"]), (2, 1))
        test = pd.DataFrame({"date": ["A", "B"], "local": [60, 240]})
        pred = {"hour_table": np.array([[60, 120, 180], [60, 120, 180]])}
        p80 = list(score_predictions(test, "local", pred, {}))[1]
        self.assertAlmostEqual(p80["pinball_min"], (0.2 + 1.6) / 2)
        self.assertAlmostEqual(p80["median_mae_min"], 1.5)


class WalkReports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scores = pd.read_csv(REPORTS / "walk_scores.csv")
        cls.policy = pd.read_csv(REPORTS / "walk_policy.csv")
        cls.cells = pd.read_csv(REPORTS / "walk_cells.csv")

    def test_accounting_by_fold(self):
        for report, expected in [(self.scores, 144), (self.policy, 288)]:
            self.assertEqual(len(report), expected)
            self.assertTrue((report.train_end < report.test_start).all())
            self.assertTrue((report.issued + report.abstained == report.attempts).all())
            self.assertTrue((report.unknown + report.resolved == report.issued).all())
            self.assertTrue((report.on_time <= report.resolved).all())
            self.assertTrue((report.coverage.isna() == (report.resolved == 0)).all())
            known = report[report.resolved > 0]
            self.assertTrue((known.lower <= known.coverage).all())
            self.assertTrue((known.coverage <= known.upper).all())

    def test_empty_weekend_is_retained(self):
        g = self.scores.query(
            "fold == 3 and segment == 'weekend' and strategy == 'via45'"
        )
        self.assertEqual(len(g), 6)
        self.assertTrue((g.unknown == 3840).all())
        self.assertTrue(
            g[["coverage", "pinball_min", "median_mae_min"]].isna().all().all()
        )
        self.assertTrue(((g.lower == 0) & (g.upper == 1)).all())
        suppressed = self.policy.query("segment == 'weekend' and gate != 'raw'")
        self.assertTrue((suppressed.abstained == 224).all())
        self.assertTrue(suppressed[["coverage", "lower", "upper"]].isna().all().all())

    def test_frozen_totals(self):
        self.assertEqual(len(self.cells), 384)
        self.assertTrue((self.cells.pass_85 >= self.cells.pass_90).all())
        self.assertTrue((self.cells.pass_90 >= self.cells.pass_95).all())
        s = self.scores.query(
            "segment == 'weekday' and q == .95 and method == 'hour_table'"
        )
        p = self.policy.query("segment == 'weekday' and q == .95 and gate == '90'")
        for table, expected in [
            (s, {"local": [52835, 55578], "via45": [53573, 56519]}),
            (p, {"local": [3100, 3233], "via45": [3154, 3299]}),
        ]:
            for strategy, counts in expected.items():
                totals = table.loc[
                    table.strategy == strategy, ["on_time", "resolved"]
                ].sum()
                self.assertEqual(totals.tolist(), counts)


if __name__ == "__main__":
    unittest.main()
