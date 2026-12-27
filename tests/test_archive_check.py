"""Offline checks for the raw journal parser and the release's sensitivity reports."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from src import archive_check as ac


def fixture(trips, calls):
    return ac.screen(
        pd.DataFrame(trips, columns=ac.FIELDS["trips"]),
        pd.DataFrame(calls, columns=ac.FIELDS["stop_times"]),
    )


class TestScreens(unittest.TestCase):
    def test_both_freshness_boundaries(self):
        offsets = [-181, -180, -91, -90, 300, 301, 600, 601]
        rows, _ = fixture(
            [(str(i), "1", 1) for i in offsets],
            [(str(i), "117S", 990, 1000, 1000 + i) for i in offsets],
        )
        self.assertEqual(
            rows.original.eq("usable").tolist(),
            [False, False, False, True, True, False, False, False],
        )
        self.assertEqual(
            rows.wide.eq("usable").tolist(),
            [False, True, True, True, True, True, True, False],
        )

    def test_direction_conflict_and_duplicate_ids(self):
        rows, info = fixture(
            [("s", "1", 1), ("n", "2", 0), ("d", "1", 1), ("d", "4", 1), ("f", "4", 1)],
            [
                (key, stop, 100, 110, 115)
                for key, stop in [
                    ("s", "117S"),
                    ("s", "117N"),
                    ("n", "123N"),
                    ("n", "123S"),
                    ("d", "117S"),
                    ("f", "117S"),
                    ("s", "130S"),
                ]
            ],
        )
        self.assertEqual(info["duplicate_trip_rows"], 2)
        self.assertEqual(info["excluded_route_trip_rows_s"], 1)
        self.assertEqual(info["direction_conflicts"], 2)
        self.assertEqual(info["excluded_n_platform_on_s_trip"], 1)
        self.assertEqual(info["excluded_s_platform_on_n_trip"], 1)
        table = ac.event_table(rows).set_index("trip_uid")
        self.assertEqual(set(table.index), {"s", "n"})
        self.assertEqual(table.at["n", "dep_123N"], 110)
        self.assertTrue(pd.isna(table.at["n", "dep_123S"]))
        self.assertEqual(table.arr_127S.count(), 0)

    def test_nulls_repeated_stops_and_screen_priority(self):
        rows, _ = fixture(
            [("s", "1", 1)],
            [
                ("s", "116S", None, 100, None),
                ("s", "116S", 99, 100, 101),
                ("s", "117S", None, None, 120),
                ("s", "118S", 120, 115, 120),
                ("s", "119S", 130, None, 135),
                ("s", "120S", None, 200, 210),
                ("s", "123S", 300, 305, None),
            ],
        )
        self.assertEqual(
            rows.original.tolist(),
            [
                "ambiguous",
                "ambiguous",
                "missing",
                "negative_dwell",
                "usable",
                "usable",
                "missing",
            ],
        )
        t = ac.event_table(rows)
        self.assertEqual(t.arr_119S.iat[0], 130)
        self.assertTrue(t.dep_119S.isna().all())
        self.assertEqual(t.dep_120S.iat[0], 200)
        self.assertTrue(t.arr_120S.isna().all())
        self.assertTrue(ac.event_table(rows.iloc[:0]).empty)
        self.assertEqual(len(ac.event_table(rows.iloc[:0]).columns), 54)

    def test_cached_events_reject_input_drift_and_rebuild_on_corruption(self):
        day = "2026-08-03"
        sample = fixture([("s", "1", 1)], [("s", "117S", 100, 110, 115)])
        with tempfile.TemporaryDirectory() as path:
            folder = Path(path)
            source = folder / "archive"
            source.write_bytes(b"fixture")
            with (
                patch.object(ac, "CACHE", folder),
                patch.object(ac, "archive", return_value=source),
                patch.object(ac, "manifest", return_value={day: ac.digest(source)}),
                patch.object(ac, "read_journal", return_value=sample) as read,
                patch.object(ac, "screen_key", return_value="a") as version,
            ):
                ac.events(day)
                ac.events(day)
                self.assertEqual(read.call_count, 1)
                (folder / day / "calls.parquet").write_bytes(b"broken")
                ac.events(day)
                self.assertEqual(read.call_count, 2)
                version.return_value = "b"
                ac.events(day)
                self.assertEqual(read.call_count, 3)
                source.write_bytes(b"drifted")
                with self.assertRaises(ValueError):
                    ac.events(day)


class TestArchiveRelease(unittest.TestCase):
    def test_daily_reproduction_and_reclassification(self):
        d = pd.read_csv(ac.REPORTS / "archive_check.csv")
        self.assertEqual(d.date.tolist(), ac.dates())
        self.assertTrue(d[["sha_match", "drop_match", "paired_match"]].all().all())
        self.assertTrue((d.sha256 == d.date.map(ac.manifest())).all())
        self.assertTrue((d.baseline_drop_rate == d.original_drop_rate).all())
        self.assertEqual(d.frozen_minutes_different.sum(), 0)
        self.assertEqual(d.original_max_initial_wait_s.isna().sum(), 6)
        self.assertTrue(
            (d.original_paired + d.paired_gained - d.paired_lost == d.wide_paired).all()
        )
        self.assertTrue((d.wide_usable >= d.original_usable).all())
        self.assertEqual(d.original_paired.sum(), 110338)
        self.assertEqual(d.wide_paired.sum(), 111187)

    def test_daily_platform_rollup(self):
        rows = pd.read_csv(ac.REPORTS / "station_calls.csv", dtype={"route_id": str})
        self.assertEqual(len(rows), len(ac.dates()) * len(ac.STOPS) * len(ac.ROUTES))
        self.assertFalse(rows.duplicated(["date", "stop_id", "route_id"]).any())
        counts = rows[["usable", "stale", "missing", "ambiguous", "negative_dwell"]]
        self.assertTrue(counts.sum(axis=1).eq(rows.calls).all())
        self.assertTrue((rows.daytime_usable <= rows.daytime_calls).all())
        ref = pd.read_csv(ac.REPORTS / "archive_check.csv").set_index("date")
        g = rows.loc[rows.stop_id.isin(ac.CORRIDOR)].groupby("date")
        self.assertTrue((g.usable.sum() == ref.original_usable).all())
        self.assertTrue((g.wide_usable.sum() == ref.wide_usable).all())
        origin = rows[rows.route_id.eq("1") & rows.stop_id.eq("117S")].set_index("date")
        self.assertTrue(
            (origin.daytime_calls.eq(0) == ref.original_max_initial_wait_s.isna()).all()
        )

    def test_common_minute_denominators(self):
        d = pd.read_csv(ac.REPORTS / "archive_sensitivity.csv")
        self.assertEqual(len(d), 8)
        self.assertTrue(d.groupby("segment").common_n.nunique().eq(1).all())
        self.assertTrue(d.common_n.le(d.paired).all())
        row = d[(d.segment == "weekday_08") & (d.screen == "wide")].iloc[0]
        self.assertEqual((row.attempts, row.paired, row.common_n), (6000, 5831, 5787))
        self.assertAlmostEqual(row.mean_saved_min, 2.316369, places=6)


if __name__ == "__main__":
    unittest.main()
