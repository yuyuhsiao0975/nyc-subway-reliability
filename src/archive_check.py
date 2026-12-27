"""Recheck daily inputs, build a two-direction event cache and assess filter sensitivity."""

import argparse
import hashlib
import inspect
import io
import json
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
import pyarrow

from .fetch import ROOT, archive, dates, digest, manifest
from .prepare import BINS, CACHE, FOCAL, REPORTS, replay, six

BASELINE = ROOT / "data/baseline_audit.csv"
ROUTES = ("1", "2", "3")
STOPS = tuple(f"{n}{side}" for side in "SN" for n in range(116, 129))
CORRIDOR = ("116S", "117S", "118S", "119S", "120S", "123S", "127S", "128S")
SCREENS = {"original": (-90, 300), "wide": (-180, 600)}
FIELDS = {
    "trips": ["trip_uid", "route_id", "direction_id"],
    "stop_times": [
        "trip_uid",
        "stop_id",
        "arrival_time",
        "departure_time",
        "marked_past",
    ],
}
FROZEN_COLS = ["wait", "to96", "local", "via15", "via45", "at96wait", "via90"]


def screen(trips, stops):
    """Independent implementation of corridor.sql, extended to both platforms."""
    duplicate = trips.trip_uid.duplicated(keep=False)
    eligible = trips.route_id.isin(ROUTES) & trips.direction_id.isin([0, 1])
    info = dict(
        duplicate_trip_rows=int(duplicate.sum()),
        excluded_route_trip_rows_s=int(
            (duplicate & eligible & trips.direction_id.eq(1)).sum()
        ),
        excluded_route_trip_rows_n=int(
            (duplicate & eligible & trips.direction_id.eq(0)).sum()
        ),
    )
    unique = trips.loc[eligible & ~duplicate & trips.trip_uid.notna()]
    calls = stops.loc[stops.stop_id.isin(STOPS)].merge(
        unique, on="trip_uid", how="inner", validate="many_to_one"
    )
    side = calls.direction_id.map({0: "N", 1: "S"})
    ok = side.eq(calls.stop_id.str[-1])
    info["direction_conflicts"] = int((~ok).sum())
    info["excluded_n_platform_on_s_trip"] = int((~ok & side.eq("S")).sum())
    info["excluded_s_platform_on_n_trip"] = int((~ok & side.eq("N")).sum())
    calls = (
        calls.loc[ok]
        .rename(columns={"arrival_time": "arr", "departure_time": "dep"})
        .reset_index(drop=True)
    )
    repeated = calls.duplicated(["trip_uid", "stop_id"], keep=False)
    lag = calls.marked_past - calls.dep.fillna(calls.arr)
    for name, (lo, hi) in SCREENS.items():
        calls[name] = np.select(
            [repeated, lag.isna(), ~lag.between(lo, hi), calls.arr.gt(calls.dep)],
            ["ambiguous", "missing", "stale", "negative_dwell"],
            default="usable",
        )
    return calls, info


def read_journal(day):
    parts = {}
    names = {f"subwaydatanyc_{day}_{k}.csv": k for k in FIELDS}
    with tarfile.open(archive(day), mode="r|xz") as journal:
        for member in journal:
            if not member.isfile() or member.name not in names:
                continue
            kind = names[member.name]
            if kind in parts:
                raise ValueError(f"{day}: duplicate {kind} member")
            parts[kind] = pd.read_csv(
                io.BytesIO(journal.extractfile(member).read()),
                usecols=FIELDS[kind],
                dtype={"route_id": str, "trip_uid": str},
            )
    if parts.keys() != FIELDS.keys():
        raise ValueError(f"{day}: missing {sorted(FIELDS.keys() - parts.keys())}")
    return screen(parts["trips"], parts["stop_times"])


def screen_key():
    """Version only extraction code and settings. Replay and reports use fresh tables."""
    rules = (
        inspect.getsource(screen),
        inspect.getsource(read_journal),
        SCREENS,
        ROUTES,
        STOPS,
        FIELDS,
    )
    return hashlib.sha256(json.dumps(rules).encode()).hexdigest()


def cached_calls(day, force=False):
    """One verified long table per journal. Never reuse a different filter or input."""
    p = archive(day)
    key = {
        "date": day,
        "sha256": digest(p),
        "archive_bytes": p.stat().st_size,
        "screen_code": screen_key(),
        "pandas_version": pd.__version__,
        "pyarrow_version": pyarrow.__version__,
        "numpy_version": np.__version__,
    }
    if key["sha256"] != manifest().get(day):
        raise ValueError(
            f"Unexpected archive for {day}. Keep the frozen reports intact."
        )
    folder = CACHE / day
    table, record = folder / "calls.parquet", folder / "calls.json"
    if not force and table.is_file() and record.is_file():
        try:
            meta = json.loads(record.read_text())
            if meta["key"] == key and meta["table_sha256"] == digest(table):
                return pd.read_parquet(table), {**key, **meta["info"]}
        except (OSError, ValueError, KeyError, TypeError):
            pass
    calls, info = read_journal(day)
    folder.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=folder) as stage:
        tmp = Path(stage) / table.name
        calls.to_parquet(tmp, index=False)
        meta = {"key": key, "table_sha256": digest(tmp), "info": info}
        tmp_meta = Path(stage) / record.name
        tmp_meta.write_text(json.dumps(meta, sort_keys=True))
        tmp.replace(table)
        tmp_meta.replace(record)
    return calls, {**key, **info}


def event_table(calls, name="original"):
    """One row per train, with all arr_* and dep_* columns even on disrupted days."""
    if name not in SCREENS:
        raise ValueError(f"Unknown screen {name}")
    valid = calls.loc[calls[name].eq("usable")]
    wide = valid.pivot(
        index=["trip_uid", "route_id"], columns="stop_id", values=["arr", "dep"]
    )
    wide = wide.reindex(columns=pd.MultiIndex.from_product([["arr", "dep"], STOPS]))
    wide.columns = ["_".join(pair) for pair in wide.columns]
    return wide.reset_index()


def events(day):
    """Both directions under the original freshness window. No downstream filtering."""
    return event_table(cached_calls(day)[0])


def station_counts(day, calls):
    """All 78 combinations, including route/platform combinations with no records."""
    usable = calls.original.eq("usable")
    in_window = (calls.dep.fillna(calls.arr) - six(day)).between(
        0, len(BINS) * 60, inclusive="left"
    )
    frame = calls[["stop_id", "route_id"]].assign(
        calls=1,
        usable=usable,
        wide_usable=calls.wide.eq("usable"),
        departures=usable & calls.dep.notna(),
        arrivals=usable & calls.arr.notna(),
        daytime_calls=in_window,
        daytime_usable=in_window & usable,
        stale=calls.original.eq("stale"),
        missing=calls.original.eq("missing"),
        ambiguous=calls.original.eq("ambiguous"),
        negative_dwell=calls.original.eq("negative_dwell"),
    )
    idx = pd.MultiIndex.from_product([STOPS, ROUTES], names=["stop_id", "route_id"])
    out = frame.groupby(["stop_id", "route_id"]).sum().reindex(idx, fill_value=0)
    out.insert(0, "date", day)
    return out.reset_index()[["date", "stop_id", "route_id", *frame.columns[2:]]]


def focal(day, calls, name):
    trains = event_table(calls, name)
    result = next(r for r in replay(day, trains, FOCAL[0]) if r.dest.iat[0] == FOCAL[1])
    return result.set_index("minute")[FROZEN_COLS]


def pair_mask(frame):
    return frame.local.notna() & frame.via45.notna()


def daily(day, ref, frozen, force=False):
    calls, info = cached_calls(day, force)
    subset = calls.loc[calls.stop_id.isin(CORRIDOR)]
    stats = dict(
        date=day,
        sha256=info["sha256"],
        baseline_sha256=ref.sha256,
        sha_match=info["sha256"] == ref.sha256,
        archive_bytes=info["archive_bytes"],
        baseline_calls=int(ref.corridor_calls),
        baseline_drop_rate=1 - ref.usable / ref.corridor_calls,
        baseline_paired=int(ref.paired),
        **{
            k: info[k]
            for k in (
                "duplicate_trip_rows",
                "excluded_route_trip_rows_s",
                "excluded_route_trip_rows_n",
                "direction_conflicts",
                "excluded_n_platform_on_s_trip",
                "excluded_s_platform_on_n_trip",
            )
        },
    )
    frames = {}
    for name in SCREENS:
        frame = frames[name] = focal(day, calls, name)
        counts = subset[name].value_counts()
        paired = pair_mask(frame)
        stats.update(
            {
                name + "_calls": len(subset),
                name + "_drop_rate": 1 - counts.get("usable", 0) / len(subset)
                if len(subset)
                else None,
                name + "_local_valid": int(frame.local.count()),
                name + "_via_valid": int(frame.via45.count()),
                name + "_paired": int(paired.sum()),
                name + "_max_initial_wait_s": frame.wait.max(),
                **{
                    f"{name}_{s}": int(counts.get(s, 0))
                    for s in (
                        "usable",
                        "stale",
                        "missing",
                        "ambiguous",
                        "negative_dwell",
                    )
                },
            }
        )
    a, b = frames["original"], frames["wide"]
    if not (frozen.index.equals(a.index) and a.index.equals(b.index)):
        raise ValueError(f"Minute grid mismatch on {day}")
    equal = a.eq(frozen) | (a.isna() & frozen.isna())
    stats["frozen_minutes_different"] = int((~equal.all(axis=1)).sum())
    stats["drop_match"] = (
        stats["baseline_calls"] == stats["original_calls"]
        and ref.usable == stats["original_usable"]
    )
    stats["paired_match"] = stats["baseline_paired"] == stats["original_paired"]
    stats["paired_gained"] = int((pair_mask(b) & ~pair_mask(a)).sum())
    stats["paired_lost"] = int((pair_mask(a) & ~pair_mask(b)).sum())
    focus = pd.DataFrame(index=a.index)
    focus["date"] = day
    for name, frame in frames.items():
        focus[name] = (frame.local - frame.via45) / 60
    return stats, station_counts(day, calls), focus.reset_index()


def sensitivity(frame):
    weekend = pd.to_datetime(frame.date).dt.weekday >= 5
    groups = {
        "all": frame,
        "weekday": frame[~weekend],
        "weekend": frame[weekend],
        "weekday_08": frame[~weekend & frame.minute.between(480, 539)],
    }
    for label, g in groups.items():
        common = g.original.notna() & g.wide.notna()
        for name in SCREENS:
            gain = g[name].dropna()
            yield dict(
                segment=label,
                screen=name,
                lower_s=SCREENS[name][0],
                upper_s=SCREENS[name][1],
                attempts=len(g),
                paired=len(gain),
                paired_rate=len(gain) / len(g),
                mean_saved_min=gain.mean(),
                win_rate=(gain > 0).mean(),
                common_n=int(common.sum()),
                common_mean_saved_min=g.loc[common, name].mean(),
                common_win_rate=(g.loc[common, name] > 0).mean(),
            )


def main(force=False):
    base = pd.read_csv(BASELINE).set_index("date", verify_integrity=True)
    frozen = pd.read_csv(ROOT / "data/focal_replays.csv.gz").set_index(
        ["date", "minute"], verify_integrity=True
    )
    if (
        base.index.tolist() != dates()
        or frozen.index.get_level_values(0).unique().tolist() != dates()
    ):
        raise ValueError("Expected the fixed 140-day input period.")
    daily_rows, station_rows, results = [], [], []
    for i, day in enumerate(dates(), 1):
        stats, stations, focus = daily(day, base.loc[day], frozen.loc[day], force)
        daily_rows.append(stats)
        station_rows.append(stations)
        results.append(focus)
        if i % 20 == 0:
            print(i, "journals checked", flush=True)
    audit = pd.DataFrame(daily_rows)
    summary = pd.DataFrame(sensitivity(pd.concat(results, ignore_index=True)))
    REPORTS.mkdir(exist_ok=True)
    audit.to_csv(REPORTS / "archive_check.csv", index=False, float_format="%.9f")
    pd.concat(station_rows).to_csv(REPORTS / "station_calls.csv", index=False)
    summary.to_csv(
        REPORTS / "archive_sensitivity.csv", index=False, float_format="%.9f"
    )
    print(
        audit[
            ["sha_match", "drop_match", "paired_match", "frozen_minutes_different"]
        ].sum()
    )
    print(summary.to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force", action="store_true", help="Ignore cached event tables"
    )
    main(parser.parse_args().force)
