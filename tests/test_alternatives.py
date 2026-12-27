import json
import unittest
import numpy as np
import pandas as pd

from src.alternatives import minimum, south
from src.archive_check import STOPS
from src.prepare import ROOT, REPORTS, six

DAY = "2026-08-03"


def trains(rows):
    frame = pd.DataFrame(rows)
    for stop in STOPS:
        for prefix in ("arr_", "dep_"):
            key = prefix + stop
            frame[key] = frame[key] + six(DAY) if key in frame else np.nan
    return frame


class South(unittest.TestCase):
    def test_same_train_and_cutoff(self):
        frame = trains(
            [
                dict(
                    route_id="1",
                    trip_uid="a",
                    dep_117S=0,
                    arr_120S=300,
                    arr_123S=600,
                    arr_127S=1410,
                ),
                dict(
                    route_id="1",
                    trip_uid="b",
                    dep_117S=1,
                    arr_120S=280,
                    arr_123S=554,
                    arr_127S=1120,
                ),
                dict(
                    route_id="2", trip_uid="c", dep_120S=345, dep_123S=644, arr_127S=991
                ),
                dict(route_id="3", trip_uid="d", dep_123S=645, arr_127S=1100),
                dict(
                    route_id="2",
                    trip_uid="e",
                    dep_123S=646,
                    arr_127S=900,
                    arr_128S=1050,
                ),
            ]
        )
        rows = list(south(DAY, frame))
        self.assertNotIn("alt45", rows[3].columns)
        row = rows[4].iloc[0]
        self.assertEqual(
            (row.local, row.via45, row.alt15, row.alt45), (1410, 991, 991, 1100)
        )
        self.assertTrue(np.isnan(rows[5].alt45.iloc[0]))
        self.assertTrue(np.isnan(row.alt90))

    def test_three_way(self):
        x = pd.read_csv(REPORTS / "same_train.csv")
        self.assertEqual(len(x), 8 * 2 * 16 * 3)
        self.assertEqual(set(x.dest), {"127S", "128S"})
        self.assertTrue((x.via96_faster + x.ties + x.via72_faster == x.triples).all())
        profiles = json.loads((ROOT / "data/south.json").read_text())
        old = json.loads((ROOT / "data/profiles.json").read_text())
        self.assertEqual(set(old), set(profiles))
        for key, g in old.items():
            for v in ("local", "via15", "via45", "via90"):
                if g[v]:
                    for col in g[v]:
                        self.assertEqual(profiles[key][v][col], g[v][col])

    def test_order(self):
        for a, b in [
            ("127S", "123S"),
            ("123N", "127N"),
            ("123N", "123N"),
            ("120S", "123N"),
        ]:
            with self.assertRaises(ValueError):
                minimum(a, b)


class North(unittest.TestCase):
    def test_reverse_direction_and_missing_arrival(self):
        from src.return_trip import north

        rows = [
            dict(route_id="1", trip_uid="s", dep_127S=0, arr_117S=620),
            dict(route_id="1", trip_uid="n", dep_127N=20, arr_117N=1122),
            dict(route_id="2", trip_uid="x", dep_127N=60, arr_120N=640),
            dict(route_id="3", trip_uid="y", dep_127N=70, arr_120N=528),
            dict(route_id="1", trip_uid="a", dep_120N=684, arr_117N=912),
            dict(route_id="1", trip_uid="b", dep_120N=685, arr_117N=987),
            dict(route_id="1", trip_uid="c", dep_120N=750, arr_117N=942),
        ]
        r = list(north(DAY, trains(rows)))[5].iloc[0]
        self.assertEqual((r.origin, r.dest), ("127N", "117N"))
        self.assertEqual((r.local, r.via15, r.via45, r.via90), (1122, 912, 987, 942))
        rows[5].pop("arr_117N")
        r = list(north(DAY, trains(rows)))[5].iloc[0]
        self.assertTrue(np.isnan(r.via45))
        rows[2].pop("arr_120N")
        r = list(north(DAY, trains(rows)))[5].iloc[0]
        self.assertTrue(np.isnan(r.via15))

    def test_return_coverage(self):
        p = json.loads((ROOT / "data/north.json").read_text())
        self.assertEqual(len(p), 384)
        self.assertTrue(all(k[3] == k[8] == "N" for k in p))
        self.assertEqual(sum(g["total"] for g in p.values()), 1612800)
        x = pd.read_csv(ROOT / "data/focal_north.csv.gz")
        self.assertEqual(len(x.drop_duplicates(["date", "minute"])), 134400)
        self.assertFalse(
            x.local.equals(pd.read_csv(ROOT / "data/focal_replays.csv.gz").local)
        )
