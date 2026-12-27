"""Optional descriptive sensitivity checks for the fixed Columbia–Times Sq experiment."""

import numpy as np


def day_intervals(df, draws=1000):
    """Resample whole dates (not independent minutes). Reuse per-day histograms."""
    rng = np.random.default_rng(123)
    out = []
    for group, g in [
        ("weekday", df[df.weekend == 0]),
        ("weekday_08", df[(df.weekend == 0) & (df.hour == 8)]),
    ]:
        valid = g.dropna(subset=["local", "via45"])
        dates, day = np.unique(valid.date, return_inverse=True)
        n = len(dates)
        stars = rng.multinomial(n, np.full(n, 1 / n), size=draws)
        weights = np.vstack((np.ones(n), stars))
        size = weights @ np.bincount(day)
        mean = (
            weights @ np.bincount(day, weights=(valid.local - valid.via45) / 60) / size
        )
        win = (
            weights
            @ np.bincount(day, weights=(valid.local > valid.via45).astype(float))
            / size
        )

        def p95(key):
            values, inverse = np.unique(valid[key].to_numpy(), return_inverse=True)
            hist = np.zeros((n, len(values)))
            np.add.at(hist, (day, inverse), 1)
            cum = np.cumsum(weights @ hist, axis=1)
            return values[(cum >= np.ceil(size * 0.95)[:, None]).argmax(axis=1)]

        tail = (p95("local") - p95("via45")) / 60
        for metric, vector in [
            ("mean_min_saved", mean),
            ("fraction_faster", win),
            ("p95_local_minus_via_min", tail),
        ]:
            lo, hi = np.quantile(vector[1:], [0.025, 0.975])
            out.append(
                dict(
                    segment=group,
                    metric=metric,
                    estimate=vector[0],
                    lo95=lo,
                    hi95=hi,
                    resampled_dates=n,
                    draws=draws,
                    seed=123,
                )
            )
    return out


def morning_grid(df, end_dev):
    # Compare identical departure minutes in the test period, without changing the rule.
    sub = df[(df.date > end_dev) & (df.weekend == 0) & (df.minute.between(505, 530))]
    rows = []
    for minute, grp in sub.groupby("minute"):
        for key in ["local", "via45"]:
            y = grp[key]
            known = int(y.count())
            hit = int((y <= (540 - minute) * 60).sum())
            rows.append(
                dict(
                    platform=f"{minute // 60:02}:{minute % 60:02}",
                    deadline="09:00",
                    strategy=key,
                    attempts=len(y),
                    known=known,
                    on_time=hit,
                    known_rate=hit / known if known else None,
                )
            )
    return rows
