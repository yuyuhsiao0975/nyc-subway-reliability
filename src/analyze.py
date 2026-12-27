"""Offline analysis. Model evaluation is separate from the empirical report."""

import json

import numpy as np
import pandas as pd
from scipy.stats import t
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_pinball_loss
from threadpoolctl import threadpool_limits

from .profiles import (
    DAYS,
    FOCUS_FILE,
    MAX_BUDGET,
    QUANTILES,
    REPORTS,
    VARS,
    fields,
    validate_grid,
    quant,
)
from .robustness import day_intervals, morning_grid

END_FIT, END_DEV = DAYS[83], DAYS[111]


def save(name, rows):
    pd.DataFrame(rows).to_csv(REPORTS / f"{name}.csv", index=False, float_format="%.6f")


def sample():
    df = fields(pd.read_csv(FOCUS_FILE))
    validate_grid(df)
    return df


def comparison(g, var):
    y = g.dropna(subset=["local", var])
    diff = (y.local - y[var]) / 60
    return dict(
        attempts=len(g),
        paired=len(y),
        days=y.date.nunique(),
        resolved=len(y) / len(g),
        save_mean=diff.mean(),
        save_median=diff.median(),
        transfer_win=(diff > 0).mean(),
        tie=(diff == 0).mean(),
        lose_over_5=(diff < -5).mean(),
        **{
            f"{k}_p{int(q * 100)}": v / 60
            for k, c in (("stay", "local"), ("change", var))
            for q, v in zip(QUANTILES, quant(y[c]))
        },
    )


def comparisons(df):
    rows = []
    groups = {
        "all": df,
        "weekday": df[df.weekend == 0],
        "weekend": df[df.weekend == 1],
        "weekday_peak": df[(df.weekend == 0) & (df.peak == 1)],
        "weekday_other": df[(df.weekend == 0) & (df.peak == 0)],
        "weekday_08": df[(df.weekend == 0) & (df.hour == 8)],
    }
    common = df.dropna(subset=VARS)
    for label, g in groups.items():
        for v in VARS[1:]:
            rows.append(dict(segment=label, policy=v, **comparison(g, v)))
    for v in VARS[1:]:
        rows.append(dict(segment="all_common", policy=v, **comparison(common, v)))
    save("paired_comparison", rows)
    cuts = pd.cut(
        df.at96wait,
        [-1, 120, 240, 360, 600, np.inf],
        labels=["0–2", "2–4", "4–6", "6–10", "10+"],
    )
    save(
        "observed_wait",
        [
            dict(interval=k, **comparison(g, "via45"))
            for k, g in df.groupby(cuts, observed=True)
            if g[["local", "via45"]].dropna().size
        ],
    )
    return rows


def regression(df):
    # Paired OLS. Cluster sandwich (CR1) by calendar day accounts for shared trains.
    g = df.dropna(subset=["local", "via45"])
    w, p = g.weekend.to_numpy(), g.peak.to_numpy()
    X = np.column_stack([np.ones(len(g)), w, p, w * p])
    y = (g.local - g.via45).to_numpy() / 60
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    residual = y - X @ b
    scores = (
        pd.DataFrame(X * residual[:, None]).groupby(g.date.to_numpy()).sum().to_numpy()
    )
    n, k = X.shape
    clusters = len(scores)
    inv = np.linalg.inv(X.T @ X)
    vcov = (
        clusters / (clusters - 1) * (n - 1) / (n - k) * inv @ (scores.T @ scores) @ inv
    )
    se = np.sqrt(np.diag(vcov))
    crit = t.ppf(0.975, clusters - 1)
    rows = [
        dict(
            term=name,
            estimate_min=beta,
            cluster_se=sd,
            lo95=beta - crit * sd,
            hi95=beta + crit * sd,
            paired_n=n,
            clusters=clusters,
            r_squared=1 - residual @ residual / np.sum((y - y.mean()) ** 2),
        )
        for name, beta, sd in zip(
            ["intercept", "weekend", "peak_hours", "weekend_x_peak"], b, se
        )
    ]
    save("paired_ols", rows)
    return rows


def lookup(g, v):
    return {
        (int(w), int(h)): quant(gr[v].dropna())
        for (w, h), gr in g.groupby(["weekend", "hour"])
        if gr[v].count()
    }


def latest(deadline, w, profile, index):
    """Hour is determined by platform readiness, never by the destination time."""
    for budget in range(1, MAX_BUDGET + 1):
        minute = deadline - budget
        if not 360 <= minute < 1320:
            continue
        qs = profile.get((w, minute // 60))
        if qs is not None and qs[index] <= budget * 60:
            return minute
    return None


def summaries(y, p, q):
    return dict(
        resolved=len(y),
        hit=(y <= p).mean(),
        pinball_min=mean_pinball_loss(y, p, alpha=q) / 60,
        mae_min=np.mean(np.abs(y - p)) / 60,
        avg_prediction_min=np.mean(p) / 60,
    )


def evaluate(df):
    result = []
    features = ["minute", "dow", "weekend"]
    for phase, last, to in [
        ("validation", END_FIT, END_DEV),
        ("test", END_DEV, DAYS[-1]),
    ]:
        train = df[df.date <= last]
        future = df[(df.date > last) & (df.date <= to)]
        for var in ["local", "via45"]:
            a = train.dropna(subset=[var])
            b = future.dropna(subset=[var])
            profile = lookup(train, var)
            # The published scorecard is a fixed experiment with a complete lookup.
            # Sparse, changing windows use the explicit accounting in walkforward.
            if set(zip(future.weekend, future.hour)).difference(profile):
                raise ValueError("Missing training cell in frozen holdout")
            empirical = np.stack([profile[(w, h)] for w, h in zip(b.weekend, b.hour)])
            reg = []
            for q in QUANTILES:
                model = HistGradientBoostingRegressor(
                    loss="quantile",
                    quantile=q,
                    learning_rate=0.08,
                    max_iter=65,
                    max_leaf_nodes=12,
                    min_samples_leaf=240,
                    l2_regularization=2.0,
                    early_stopping=False,
                    random_state=27,
                )
                model.fit(a[features], a[var])
                reg.append(model.predict(b[features]))
            pred = np.sort(np.column_stack(reg), axis=1)
            for algorithm, mat in [("hour_table", empirical), ("quantile_gbm", pred)]:
                for i, q in enumerate(QUANTILES):
                    for segment, mask in [
                        ("all", np.ones(len(b), dtype=bool)),
                        ("weekday", b.weekend.to_numpy() == 0),
                        ("weekend", b.weekend.to_numpy() == 1),
                    ]:
                        total = (
                            len(future)
                            if segment == "all"
                            else int(
                                (future.weekend == int(segment == "weekend")).sum()
                            )
                        )
                        if not mask.any():
                            raise ValueError("Empty segment in frozen holdout")
                        metrics = summaries(b[var].to_numpy()[mask], mat[mask, i], q)
                        result.append(
                            dict(
                                phase=phase,
                                train_end=last,
                                eval_end=to,
                                strategy=var,
                                method=algorithm,
                                segment=segment,
                                q=q,
                                fit_rows=len(a),
                                attempts=total,
                                **metrics,
                            )
                        )
    save("model_scores", result)
    return [r for r in result if r["phase"] == "test" and r["segment"] == "all"]


def policy_backtest(df):
    # This diagnostic deliberately also scores low-completeness groups for comparison.
    # The report hides departure advice when completeness is below 90%.
    history = df[df.date <= END_DEV]
    test = df[df.date > END_DEV]
    result = []
    for var in ["local", "via45"]:
        prof = lookup(history, var)
        for w, sub in test.groupby("weekend"):
            arr = sub.pivot(index="date", columns="minute", values=var)
            for i, q in enumerate(QUANTILES):
                for label, goals in [
                    ("quarter_hours", range(480, 1320, 15)),
                    ("09:00", [540]),
                    ("10:00", [600]),
                ]:
                    times = [latest(goal, w, prof, i) for goal in goals]
                    successes = known = 0
                    for goal, minute in zip(goals, times):
                        if minute is None:
                            raise ValueError(
                                "Frozen holdout requires a plan for every deadline"
                            )
                        y = arr[minute]
                        successes += int((y <= (goal - minute) * 60).sum())
                        known += int(y.count())
                    attempts = len(arr) * len(goals)
                    result.append(
                        dict(
                            strategy=var,
                            weekend=w,
                            q=q,
                            deadline=label,
                            days=len(arr),
                            attempts=attempts,
                            resolved=known,
                            on_time=successes,
                            observed_rate=successes / known if known else None,
                            all_fail_bound=successes / attempts,
                            all_pass_bound=(successes + attempts - known) / attempts,
                            platform_minute=times[0] if len(times) == 1 else None,
                        )
                    )
    save("deadline_backtest", result)
    return [r for r in result if r["q"] == 0.95 and r["deadline"] == "quarter_hours"]


def main():
    REPORTS.mkdir(exist_ok=True)
    df = sample()
    table = comparisons(df)
    with threadpool_limits(limits=1):
        ols = regression(df)
        save("day_bootstrap", day_intervals(df))
        save("same_start_0900", morning_grid(df, END_DEV))
        scores = evaluate(df)
    policy = policy_backtest(df)
    result = dict(
        start=DAYS[0],
        end=DAYS[-1],
        train_end=END_FIT,
        dev_end=END_DEV,
        days=len(DAYS),
        paired=[r for r in table if r["policy"] == "via45"],
        ols=ols,
        test=scores,
        policy=policy,
    )
    (REPORTS / "summary.json").write_text(
        json.dumps(result, indent=2, allow_nan=False, default=int)
    )
    print("Paired regression, quantile models and deadline backtest complete.")


if __name__ == "__main__":
    main()
