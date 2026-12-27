import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.analyze import sample
from src.calendar_audit import STAGES, classify
from src.fetch import verify
from src.prepare import REPORTS, board
from src.profiles import DAYS, HIST_FILE, validate_grid


class Integrity(unittest.TestCase):
    def test_corrupt_input(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "archive"
            p.write_bytes(b"broken")
            with self.assertRaises(ValueError):
                verify(DAYS[0], p)

    def test_frozen_examples(self):
        d = sample()
        self.assertEqual(len(d.dropna(subset=["local", "via45"])), 110338)
        x = d.query("weekend == 0 and hour == 8").dropna(subset=["local", "via45"])
        self.assertEqual(len(x), 5801)
        self.assertEqual((x.local > x.via45).sum(), 5194)
        self.assertAlmostEqual((x.local - x.via45).mean() / 60, 2.311435, 5)
        h = pd.read_csv(REPORTS / "deadline_backtest.csv")
        h = h.query("q == .95 and weekend == 0 and deadline == '09:00'")
        self.assertEqual(
            h.set_index("strategy")[
                ["platform_minute", "on_time", "resolved"]
            ].T.to_dict("list"),
            {"local": [517, 20, 20], "via45": [519, 18, 20]},
        )

    def test_changed_grid(self):
        d = sample()
        d.loc[0, "minute"] = 1320
        with self.assertRaises(ValueError):
            validate_grid(d)
        d.loc[0, "minute"] = 361
        with self.assertRaises(ValueError):
            validate_grid(d)

    def test_wait_boundary_and_tie(self):
        trains = pd.DataFrame(dict(trip_uid=["x", "a"], dep_117S=[3700, 3700]))
        x = board(trains, "117S", np.array([99, 100, 3700, 3701]))
        self.assertEqual(x.trip_uid[1:3].tolist(), ["a", "a"])
        self.assertTrue(x.trip_uid.iloc[[0, 3]].isna().all())

    def test_daily_accounting(self):
        d = sample()
        a = pd.read_csv(REPORTS / "archive_audit.csv")
        pd.testing.assert_series_equal(
            d.groupby("date").wait.max(),
            a.set_index("date").max_initial_wait_s,
            check_names=False,
        )
        self.assertEqual(a.max_initial_wait_s.isna().sum(), 6)
        c = pd.read_csv(REPORTS / "calendar.csv")
        self.assertTrue(c[STAGES].sum(axis=1).eq(960).all())
        self.assertEqual(c.paired.eq(0).sum(), 8)
        self.assertEqual(c.paired.sum(), (classify(d) == "paired").sum())
        self.assertEqual(c.query("weekend==1").paired.sum(), 17841)
        self.assertTrue((c[c.unresolved > 0].cause == "unknown").all())
        self.assertEqual(len(pd.read_csv(REPORTS / "intermediate_flags.csv")), 7)

    def test_empirical_medians(self):
        g = json.loads(HIST_FILE.read_text())["117S-127S-1-15"]
        self.assertEqual(g["via45"]["mid"]["5"], 1196)
