"""Build compact empirical distributions for the report and an offline model input."""

import json

import numpy as np
import pandas as pd

from .prepare import BINS, CACHE, DESTS, FOCAL, ORIGINS, REPORTS, ROOT, WALKS, dates

FOCUS_FILE = ROOT / "data/focal_replays.csv.gz"
HIST_FILE = ROOT / "data/profiles.json"
DAYS = dates()
VARS = ["local"] + [f"via{w}" for w in WALKS]
QUANTILES = (0.5, 0.8, 0.95)
MAX_BUDGET = 90


def fields(df):
    out = df.copy()
    out["hour"] = out.minute // 60
    out["dow"] = pd.to_datetime(out.date).dt.dayofweek
    out["weekend"] = (out.dow >= 5).astype(int)
    out["peak"] = out.hour.isin([7, 8, 9, 16, 17, 18]).astype(int)
    return out


def quant(x):
    return np.quantile(x, QUANTILES, method="inverted_cdf")


def distribution(g, key):
    """Seconds for quantiles, exact counts for whole-minute budgets."""
    a = g[key].dropna().to_numpy()
    if not len(a):
        return None
    result = {
        "n": len(a),
        "d": int(g.loc[g[key].notna(), "date"].nunique()),
        "q": quant(a).astype(int).tolist(),
        "cdf": np.searchsorted(
            np.sort(a), np.arange(MAX_BUDGET + 1) * 60, side="right"
        ).tolist(),
        "mid": {
            int(d): int(quant(x.dropna())[0])
            for d, x in g.groupby("dow")[key]
            if x.count()
        },
    }
    if key != "local":
        diff = (g.local - g[key]).dropna()
        if len(diff):
            result["pair"] = [
                len(diff),
                int((diff > 0).sum()),
                int((diff == 0).sum()),
                round(float(diff.mean()), 2),
            ]
    return result


def validate_grid(x, all_pairs=False):
    """Check the Cartesian grid, including minutes that have no resolved outcome."""
    keys = ["date", "minute"]
    size = len(DAYS) * len(BINS)
    bad = not x.date.isin(DAYS).all() or not x.minute.isin(BINS).all()
    if all_pairs:
        keys += ["origin", "dest"]
        size *= len(ORIGINS) * len(DESTS)
        bad = bad or not x.origin.isin(ORIGINS).all() or not x.dest.isin(DESTS).all()
    if bad or len(x) != size or x.duplicated(keys).any():
        raise ValueError("Unexpected or duplicate simulated start")


def main():
    actual = pd.read_csv(CACHE / "manifest.csv").date.tolist()
    if actual != DAYS:
        raise ValueError(
            "Expected the fixed 20-week manifest. Re-run src.prepare with the default dates."
        )
    pieces = [pd.read_parquet(CACHE / day / "replay.parquet") for day in DAYS]
    x = fields(pd.concat(pieces, ignore_index=True))
    validate_grid(x, all_pairs=True)
    focal = x[(x.origin == FOCAL[0]) & (x.dest == FOCAL[1])]
    focal[
        [
            "date",
            "minute",
            "wait",
            "to96",
            "local",
            "via15",
            "via45",
            "at96wait",
            "via90",
        ]
    ].to_csv(
        FOCUS_FILE,
        index=False,
        float_format="%.0f",
        compression={"method": "gzip", "mtime": 0},
    )
    payload = {}
    records = []
    for (o, d, w, h), g in x.groupby(["origin", "dest", "weekend", "hour"]):
        key = f"{o}-{d}-{w}-{h}"
        payload[key] = {"total": len(g), "dates": g.date.nunique()}
        for v in VARS:
            item = distribution(g, v)
            payload[key][v] = item
            if not item:
                continue
            records.append(
                dict(
                    origin=o,
                    dest=d,
                    weekend=w,
                    hour=h,
                    strategy=v,
                    minutes=len(g),
                    resolved=item["n"],
                    dates=item["d"],
                    resolved_pct=100 * item["n"] / len(g),
                    **dict(zip(["p50_s", "p80_s", "p95_s"], item["q"])),
                )
            )
    HIST_FILE.write_text(json.dumps(payload, separators=(",", ":"), allow_nan=False))
    pd.DataFrame(records).to_csv(
        REPORTS / "profiles.csv", index=False, float_format="%.3f"
    )
    waits = x[x.dest == FOCAL[1]].groupby(["origin", "weekend", "hour"]).wait
    waits.agg(
        ["size", "count", "mean", "median", "std", lambda s: s.quantile(0.95)]
    ).rename(columns={"<lambda_0>": "p95"}).to_csv(
        REPORTS / "station_wait_seconds.csv", float_format="%.2f"
    )
    print(
        len(x), "simulated platform minutes across 12 pairs.", len(payload), "profiles."
    )


if __name__ == "__main__":
    main()
