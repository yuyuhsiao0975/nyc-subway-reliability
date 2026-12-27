import json
import sqlite3
import unittest

import numpy as np
import pandas as pd

from src.analyze import END_DEV, END_FIT, latest, sample
from src.prepare import REPORTS, SQL, board, leg, replay, six
from src.profiles import DAYS, HIST_FILE, quant


class TestRules(unittest.TestCase):
    def test_timezone(self):
        self.assertEqual(six("2026-11-01") - six("2026-10-31"), 25 * 3600)
        self.assertEqual(six("2026-03-08") - six("2026-03-07"), 23 * 3600)

    def test_no_cherry_picking(self):
        trains = pd.DataFrame(
            dict(trip_uid=["b", "a"], dep_117S=[200, 100], arr_127S=[900, np.nan])
        )
        x = board(trains, "117S", np.array([99, 100, 101, 201, np.nan]))
        self.assertEqual(x.trip_uid[:3].tolist(), ["a", "a", "b"])
        self.assertTrue(np.isnan(x.arr_127S.iloc[0]))
        self.assertTrue(x.trip_uid.iloc[3:].isna().all())

    def test_temporal_and_geographic_sanity(self):
        x = leg(np.array([0, 130, 1000]), np.array([25, 110, 200]), "117S", "127S")
        self.assertTrue(np.isnan(x[:2]).all())
        self.assertEqual(x[2], 1000)

    def test_connection_cutoff(self):
        day = DAYS[0]
        t = six(day)
        a = pd.DataFrame(
            {
                "trip_uid": ["u", "v", "w"],
                "route_id": ["1", "2", "3"],
                "dep_117S": [t + 60, None, None],
                "arr_120S": [t + 300, None, None],
                "dep_120S": [t + 330, t + 344, t + 345],
                "arr_127S": [t + 1150, t + 800, t + 900],
                "arr_123S": [t + 700, t + 580, t + 590],
                "arr_128S": [t + 1240, t + 910, t + 999],
            }
        )
        result = list(replay(day, a, "117S"))[1]
        self.assertEqual(
            list(result.loc[0, ["local", "via15", "via45"]]), [1150, 800, 900]
        )
        self.assertTrue(np.isnan(result.via90.iloc[0]))

    def test_hour_boundary(self):
        profile = {(0, 9): [700, 1000, 1500], (0, 8): [800, 1200, 1800]}
        self.assertEqual(latest(550, 0, profile, 2), 520)
        self.assertIsNone(latest(350, 0, profile, 2))
        self.assertEqual(quant([1, 2, 3, 4, 5]).tolist(), [3, 4, 5])

    def test_sql(self):
        with sqlite3.connect(":memory:") as db:
            db.executescript("""
             CREATE TABLE trips (trip_uid,route_id,direction_id,num_schedule_changes,num_schedule_rewrites);
             INSERT INTO trips VALUES ('x','1',1,0,0), ('y','1',0,0,0);
             CREATE TABLE stops (trip_uid,stop_id,arrival_time,departure_time,marked_past);
             INSERT INTO stops VALUES ('x','117S',90,100,110),('x','120S',100,120,500),
               ('y','117S',90,100,110),('x','127S',600,620,630),('x','127S',601,621,631);
            """)
            self.assertEqual(
                pd.read_sql_query(SQL, db).status.tolist(),
                ["usable", "stale", "ambiguous", "ambiguous"],
            )


class TestOutputs(unittest.TestCase):
    def test_grid(self):
        d = sample()
        self.assertEqual(len(d), 134400)
        self.assertTrue(d.groupby("date").minute.size().eq(960).all())
        self.assertTrue((d.wait.dropna() >= 0).all())
        self.assertEqual(
            int(d[["local", "via45"]].dropna().shape[0]),
            pd.read_csv(REPORTS / "archive_audit.csv").paired.sum(),
        )
        self.assertTrue(
            ((d.at96wait.dropna() >= 45) & (d.at96wait.dropna() <= 3645)).all()
        )

    def test_profiles(self):
        x = json.loads(HIST_FILE.read_text())
        self.assertEqual(len(x), 384)
        for g in x.values():
            for key in ("local", "via15", "via45", "via90"):
                v = g[key]
                if not v:
                    continue
                self.assertEqual(v["q"], sorted(v["q"]))
                self.assertEqual(v["cdf"], sorted(v["cdf"]))
                self.assertLessEqual(v["cdf"][-1], v["n"])
                self.assertLessEqual(v["n"], g["total"])
        d = sample().query("weekend==0 and hour==8")
        self.assertEqual(
            x["117S-127S-0-8"]["via45"]["q"], quant(d.via45.dropna()).tolist()
        )

    def test_holdout(self):
        self.assertLess(END_FIT, END_DEV)
        m = pd.read_csv(REPORTS / "model_scores.csv")
        self.assertTrue((m.train_end < m.eval_end).all())
        self.assertTrue(
            m.query("phase=='test' and segment=='all'").attempts.eq(28 * 960).all()
        )
        self.assertTrue(m.hit.between(0, 1).all())
        p = pd.read_csv(REPORTS / "deadline_backtest.csv").dropna(
            subset=["observed_rate"]
        )
        self.assertTrue((p.all_fail_bound <= p.observed_rate + 1e-6).all())
        self.assertTrue((p.all_pass_bound >= p.observed_rate - 1e-6).all())


if __name__ == "__main__":
    unittest.main()
