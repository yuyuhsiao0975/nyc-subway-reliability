"""Read daily archives as streams, audit stops, reconstruct paired journeys."""

import argparse
import hashlib
from pathlib import Path
import io
import json
import sqlite3
import tarfile
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from .fetch import END, ROOT, START, archive, dates, digest, verify

NY = ZoneInfo("America/New_York")
ORIGINS = ("116S", "117S", "118S", "119S")
DESTS = ("123S", "127S", "128S")
FOCAL = ("117S", "127S")
WALKS = (15, 45, 90)
BINS = np.arange(360, 1320)
CACHE = ROOT / "data/cache"
SQL = (ROOT / "sql/corridor.sql").read_text()
REPORTS = ROOT / "reports"


def six(day):
    # Localize 06:00 directly. A local midnight + 6 elapsed hours fails on DST dates.
    return int(datetime.fromisoformat(day + "T06:00").replace(tzinfo=NY).timestamp())


def extract(day):
    p = archive(day)
    parts = {}
    with tarfile.open(p, mode="r|xz") as tf:
        for member in tf:
            for key in ("trips", "stop_times"):
                if member.name == f"subwaydatanyc_{day}_{key}.csv" and member.isfile():
                    cols = (
                        [
                            "trip_uid",
                            "route_id",
                            "direction_id",
                            "num_schedule_changes",
                            "num_schedule_rewrites",
                        ]
                        if key == "trips"
                        else [
                            "trip_uid",
                            "stop_id",
                            "arrival_time",
                            "departure_time",
                            "marked_past",
                        ]
                    )
                    frame = pd.read_csv(
                        io.BytesIO(tf.extractfile(member).read()),
                        usecols=cols,
                        dtype={"route_id": str},
                    )
                    if key == "stop_times":
                        frame = frame[frame.stop_id.isin((*ORIGINS, "120S", *DESTS))]
                    parts[key] = frame
    duplicate = parts["trips"].trip_uid.duplicated(keep=False)
    relevant = parts["trips"].route_id.isin(["1", "2", "3"]) & parts[
        "trips"
    ].direction_id.eq(1)
    with sqlite3.connect(":memory:") as db:
        parts["trips"][relevant & ~duplicate].to_sql("trips", db, index=False)
        parts["stop_times"].to_sql("stops", db, index=False)
        calls = pd.read_sql_query(SQL, db)
    audit = dict(
        date=day,
        sha256=digest(p),
        archive_bytes=p.stat().st_size,
        n_trips=len(parts["trips"]),
        duplicate_trip_rows=int(duplicate.sum()),
        excluded_route_trip_rows=int((relevant & duplicate).sum()),
        corridor_calls=len(calls),
        changed_calls=int(calls.changes.gt(0).sum()),
        **calls.status.value_counts().to_dict(),
    )
    good = calls[calls.status == "usable"]
    wide = good.pivot(
        index=["trip_uid", "route_id"], columns="stop_id", values=["arr", "dep"]
    )
    wide = wide.reindex(
        columns=pd.MultiIndex.from_product([["arr", "dep"], (*ORIGINS, "120S", *DESTS)])
    )
    wide.columns = ["_".join(col) for col in wide.columns]
    return wide.reset_index(), audit


def board(trains, station, ready):
    """Board first observed departure at or after readiness. No destination look-ahead."""
    key = "dep_" + station
    pool = (
        trains.dropna(subset=[key])
        .sort_values([key, "trip_uid"])
        .reset_index(drop=True)
    )
    idx = np.searchsorted(pool[key].to_numpy(), ready, side="left")
    chosen = pool.reindex(idx).reset_index(drop=True)
    wait = chosen[key].to_numpy() - ready
    # Beyond one hour, record unresolved rather than assuming a normal ride.
    return chosen.where(pd.Series((wait >= 0) & (wait <= 3600), index=chosen.index))


STATIONS = pd.read_csv(ROOT / "data/stations.csv").set_index("stop_id")


def min_elapsed(a, b):
    # Conservative sanity screen, not a claim about a train's actual top speed.
    lat1, lon1, lat2, lon2 = np.radians(
        STATIONS.loc[[a, b], ["stop_lat", "stop_lon"]].values.ravel()
    )
    h = (
        np.sin((lat2 - lat1) / 2) ** 2
        + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    )
    km = 2 * 6371 * np.arcsin(np.sqrt(h))
    return km / 100 * 3600


def leg(arr, dep, a, b):
    return np.where(arr - dep >= min_elapsed(a, b), arr, np.nan)


def replay(day, trains, origin):
    ready = six(day) + (BINS - 360) * 60
    local = board(trains[trains.route_id == "1"], origin, ready)
    dep = local["dep_" + origin].to_numpy()
    at96 = leg(local.arr_120S.to_numpy(), dep, origin, "120S")
    express = trains[trains.route_id.isin(["2", "3"])]
    transfers = {w: board(express, "120S", at96 + w) for w in WALKS}
    for dst in DESTS:
        direct = leg(local["arr_" + dst].to_numpy(), dep, origin, dst)
        out = {
            "date": day,
            "minute": BINS,
            "origin": origin,
            "dest": dst,
            "wait": dep - ready,
            "to96": at96 - ready,
            "local": direct - ready,
        }
        for w, x in transfers.items():
            second = x.dep_120S.to_numpy()
            out[f"via{w}"] = (
                leg(x["arr_" + dst].to_numpy(), second, "120S", dst) - ready
            )
            if w == 45:
                out["at96wait"] = second - at96
        yield pd.DataFrame(out)


def generate(day, force=False):
    verify(day, archive(day))
    version = hashlib.sha256(
        Path(__file__).read_bytes()
        + SQL.encode()
        + (ROOT / "data/stations.csv").read_bytes()
    ).hexdigest()
    folder = CACHE / day
    result = folder / "replay.parquet"
    if not force and result.exists() and (folder / "audit.json").exists():
        try:
            meta = json.loads((folder / "audit.json").read_text())
            if (
                meta.get("pipeline") == version
                and meta["sha256"] == digest(archive(day))
                and meta.get("replay_sha256") == digest(result)
            ):
                return meta
        except (ValueError, KeyError, OSError, TypeError, AttributeError):
            pass
    trains, meta = extract(day)
    frames = [frame for origin in ORIGINS for frame in replay(day, trains, origin)]
    journeys = pd.concat(frames, ignore_index=True)
    focus = journeys[(journeys.origin == FOCAL[0]) & (journeys.dest == FOCAL[1])]
    meta.update(
        pipeline=version,
        local_valid=int(focus.local.count()),
        via_valid=int(focus.via45.count()),
        paired=int(focus[["local", "via45"]].dropna().shape[0]),
        max_initial_wait_s=float(focus.wait.max()) if focus.wait.count() else None,
    )
    folder.mkdir(exist_ok=True, parents=True)
    journeys.to_parquet(result, index=False)
    meta["replay_sha256"] = digest(result)
    (folder / "audit.json").write_text(json.dumps(meta))
    return meta


def assemble(days, force=False):
    if not all(archive(day).exists() for day in days):
        raise FileNotFoundError(
            "Missing archive(s). Run python -m src.fetch for the full period."
        )
    rows = [generate(day, force) for day in days]
    REPORTS.mkdir(exist_ok=True)
    df = pd.DataFrame(rows)
    # A day with no observed train has no maximum wait. Fill only count columns.
    for count in ("ambiguous", "missing", "negative_dwell", "usable", "stale"):
        if count in df:
            df[count] = df[count].fillna(0).astype(int)
    if list(days) == dates():
        df.drop(columns=["pipeline", "replay_sha256"]).to_csv(
            REPORTS / "archive_audit.csv", index=False
        )
    df.to_csv(CACHE / "manifest.csv", index=False)
    print(len(rows), "days. Paired focus minutes:", int(df.paired.sum()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start", default=START)
    p.add_argument("--end", default=END)
    p.add_argument(
        "--force", action="store_true", help="Rebuild cache after SQL/replay changes"
    )
    a = p.parse_args()
    assemble(dates(a.start, a.end), a.force)
