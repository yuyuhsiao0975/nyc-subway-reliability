"""Rebuild downtown alternatives from the very same initial train at each minute."""

import json
from functools import lru_cache

import numpy as np
import pandas as pd

from .archive_check import events
from .fetch import verify, archive
from .prepare import (
    BINS,
    CACHE,
    DESTS,
    ORIGINS,
    REPORTS,
    ROOT,
    WALKS,
    board,
    min_elapsed,
    six,
)
from .profiles import DAYS, distribution, fields, validate_grid


# North and south platforms share the reference station coordinates.
@lru_cache(maxsize=None)
def minimum(a, b):
    if a[-1] != b[-1] or (int(a[:-1]) < int(b[:-1])) != (a[-1] == "S") or a == b:
        raise ValueError("Invalid direction or stop order")
    return min_elapsed(a[:3] + "S", b[:3] + "S")


def arrival(train, a, b):
    start = train["dep_" + a].to_numpy()
    end = train["arr_" + b].to_numpy()
    return np.where(end - start >= minimum(a, b), end, np.nan)


def connection(first, following, origin, change, seconds):
    ready = arrival(first, origin, change) + seconds
    return board(following, change, ready)


def south(day, trains):
    one = trains[trains.route_id == "1"]
    other = trains[trains.route_id.isin(["2", "3"])]
    t = six(day) + 60 * (BINS - 360)
    for o in ORIGINS:
        first = board(one, o, t)
        # Both branches commit before inspecting a single destination time.
        choices = {
            (c, s): connection(first, other, o, c, s)
            for c in ("120S", "123S")
            for s in WALKS
        }
        for dest in DESTS:
            out = dict(
                date=day,
                minute=BINS,
                origin=o,
                dest=dest,
                local=arrival(first, o, dest) - t,
            )
            for (c, seconds), next_train in choices.items():
                if dest == c:
                    continue
                name = "via" if c == "120S" else "alt"
                out[name + str(seconds)] = arrival(next_train, c, dest) - t
            yield pd.DataFrame(out)


def metrics(g, var):
    item = distribution(g, var)
    if not item:
        return None
    item["mean"] = round(g[var].mean(), 4)
    if var != "local" and "pair" in item:
        paired = g[["date", "local", var]].dropna()
        item.update(
            pdays=paired.date.nunique(),
            slow=int((paired[var] - paired.local > 300).sum()),
            base=round(paired.local.mean(), 4),
            ride=round(paired[var].mean(), 4),
        )
    return item


def summarize(x, side):
    payload, records, common = {}, [], []
    for (o, d, w, h), g in x.groupby(["origin", "dest", "weekend", "hour"]):
        group = dict(total=len(g), dates=g.date.nunique())
        cols = ["local"] + ["via" + str(s) for s in WALKS]
        if side == "S" and d != "123S":
            cols.extend("alt" + str(s) for s in WALKS)
        for v in cols:
            m = group[v] = metrics(g, v)
            p = (m or {}).get("pair")
            records.append(
                dict(
                    origin=o,
                    dest=d,
                    weekend=w,
                    hour=h,
                    strategy=v,
                    total=len(g),
                    resolved=m["n"] if m else 0,
                    dates=m["d"] if m else 0,
                    mean_s=m["mean"] if m else None,
                    **dict(
                        zip(["p50_s", "p80_s", "p95_s"], m["q"] if m else [None] * 3)
                    ),
                    paired=p[0] if p else None,
                    paired_dates=m["pdays"] if p else None,
                    wins=p[1] if p else None,
                    ties=p[2] if p else None,
                    saved_min=(m["base"] - m["ride"]) / 60 if p else None,
                    lose_over_5_rate=m["slow"] / p[0] if p else None,
                )
            )
        if "alt45" in cols:
            for s in WALKS:
                a, b = "via" + str(s), "alt" + str(s)
                z = g[["local", a, b, "date"]].dropna()
                row = dict(
                    origin=o,
                    dest=d,
                    weekend=w,
                    hour=h,
                    seconds=s,
                    total=len(g),
                    triples=len(z),
                    dates=z.date.nunique(),
                    via96_saved_min=(z.local - z[a]).mean() / 60,
                    via72_saved_min=(z.local - z[b]).mean() / 60,
                    via96_faster=int((z[a] < z[b]).sum()),
                    ties=int((z[a] == z[b]).sum()),
                    via72_faster=int((z[a] > z[b]).sum()),
                )
                common.append(row)
                group["common" + str(s)] = [
                    len(z),
                    row["dates"],
                    row["via96_faster"],
                    row["ties"],
                    row["via72_faster"],
                ]
        payload[f"{o}-{d}-{w}-{h}"] = group
    fname = "south" if side == "S" else "north"
    (ROOT / f"data/{fname}.json").write_text(
        json.dumps(payload, separators=(",", ":"), allow_nan=False)
    )
    pd.DataFrame(records).to_csv(
        REPORTS / f"{fname}_routes.csv", index=False, float_format="%.7f"
    )
    if common:
        pd.DataFrame(common).to_csv(
            REPORTS / "same_train.csv", index=False, float_format="%.7f"
        )
    print(fname, len(x), "starts,", len(payload), "hourly profiles")


def build(fn, side):
    daily = []
    for day in DAYS:
        verify(day, archive(day))
        frame = pd.concat(fn(day, events(day)), ignore_index=True)
        if side == "S":
            cols = [
                "date",
                "minute",
                "origin",
                "dest",
                "local",
                "via15",
                "via45",
                "via90",
            ]
            ref = pd.read_parquet(CACHE / day / "replay.parquet", columns=cols)
            pd.testing.assert_frame_equal(frame[cols], ref, check_exact=True)
        daily.append(frame)
    x = fields(pd.concat(daily, ignore_index=True))
    if side == "S":
        validate_grid(x, all_pairs=True)
    else:
        validate_grid(
            x.assign(origin=x.dest.str[:3] + "S", dest=x.origin.str[:3] + "S"),
            all_pairs=True,
        )
    summarize(x, side)
    o, d = ("117S", "127S") if side == "S" else ("127N", "117N")
    selected = x[(x.origin == o) & (x.dest == d)]
    if side == "S":
        cols = ["date", "minute", "alt15", "alt45", "alt90"]
        name = "focal_72"
    else:
        cols = ["date", "minute", "local", "via15", "via45", "via90"]
        name = "focal_north"
    selected[cols].to_csv(
        ROOT / f"data/{name}.csv.gz",
        index=False,
        float_format="%.0f",
        compression={"method": "gzip", "mtime": 0},
    )


if __name__ == "__main__":
    build(south, "S")
