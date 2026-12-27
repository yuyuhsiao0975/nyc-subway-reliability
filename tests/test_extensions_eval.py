"""Check the separate 72 St and uptown retrospective evaluation."""

import unittest

import numpy as np
import pandas as pd

from src.extensions_eval import END_DEV, REPORTS, downtown, evaluate, paired, uptown


class ExtensionDeadlines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = pd.read_csv(REPORTS / "extension_deadlines.csv")

    def test_coverage_and_scope(self):
        r = self.rows
        self.assertEqual(len(r), 20)
        self.assertFalse(
            r.duplicated(["direction", "strategy", "deadline", "gate"]).any()
        )
        self.assertFalse(((r.direction == "uptown") & (r.strategy == "alt45")).any())
        self.assertTrue((r.train_end < r.test_start).all())
        self.assertTrue((r.issued + r.abstained == r.attempts).all())
        self.assertTrue((r.unknown + r.resolved == r.issued).all())
        self.assertTrue(((r.lower <= r.coverage) & (r.coverage <= r.upper)).all())

    def test_original_holdout_unchanged(self):
        frozen = pd.read_csv(REPORTS / "deadline_backtest.csv")
        expected = frozen.query("q == .95 and weekend == 0 and deadline != '10:00'")
        new = self.rows.query(
            "direction == 'downtown' and gate == 'raw' and strategy != 'alt45'"
        )
        cols = [
            "strategy",
            "deadline",
            "attempts",
            "resolved",
            "on_time",
            "platform_minute",
        ]
        pd.testing.assert_frame_equal(
            new[cols].reset_index(drop=True), expected[cols].reset_index(drop=True)
        )

    def test_named_deadlines_and_unknowns(self):
        named = self.rows.query("gate == '90' and deadline != 'quarter_hours'")
        result = {
            (r.direction, r.strategy): (
                r.platform_time,
                r.on_time,
                r.resolved,
                r.unknown,
            )
            for r in named.itertuples()
        }
        self.assertEqual(
            result,
            {
                ("downtown", "local"): ("08:37", 20, 20, 0),
                ("downtown", "via45"): ("08:39", 18, 20, 0),
                ("downtown", "alt45"): ("08:36", 19, 20, 0),
                ("uptown", "local"): ("17:32", 12, 12, 8),
                ("uptown", "via45"): ("17:33", 15, 17, 3),
            },
        )

    def test_future_changes_do_not_select_plans(self):
        for name, df in (("downtown", downtown()), ("uptown", uptown())):
            cols = ["local", "via45"] + (["alt45"] if name == "downtown" else [])
            df.loc[df.date > END_DEV, cols] = np.nan
            changed = pd.DataFrame(evaluate(df, name))
            expected = self.rows[self.rows.direction == name].reset_index(drop=True)
            self.assertTrue((changed.resolved == 0).all())
            self.assertTrue((changed.issued == expected.issued).all())
            np.testing.assert_allclose(
                changed.mean_planned_min, expected.mean_planned_min
            )

    def test_strict_five_minutes_and_joint_denominator(self):
        x = pd.DataFrame(
            dict(
                date=["a"] * 5,
                weekend=[0] * 5,
                hour=[8] * 5,
                local=[100, 100, 100, 100, np.nan],
                alt45=[400, 401, 100, 99, 1],
            )
        )
        r = paired(x, "alt45", 8)
        self.assertEqual((r["pair_attempts"], r["paired"]), (5, 4))
        self.assertEqual(
            (r["paired_wins"], r["paired_ties"], r["lose_over_5"]), (1, 1, 1)
        )
        self.assertEqual(r["lose_over_5_rate"], 0.25)
        self.assertEqual(r["saved_min"], -2.5)


if __name__ == "__main__":
    unittest.main()
