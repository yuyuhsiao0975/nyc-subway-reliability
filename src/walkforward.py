"""Retrospective expanding-window checks on the frozen Columbia replay."""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from .analyze import latest, lookup, sample
from .prepare import BINS
from .profiles import DAYS, QUANTILES, REPORTS

GATES = ("raw", "85", "90", "95")
GOALS = range(480, 1320, 15)
FEATURES = ["minute", "dow", "weekend"]


def split(df):
    """Eight weeks of history, then six disjoint two-week test windows."""
    grid = pd.MultiIndex.from_product([DAYS, BINS], names=["date", "minute"])
    if not df.set_index(["date", "minute"]).index.equals(grid):
        raise ValueError("Expected a sorted, complete grid from 06:00 to 21:59")
    for start in range(56, len(DAYS), 14):
        history = df[df.date < DAYS[start]]
        test = df[df.date.between(DAYS[start], DAYS[start + 13])]
        yield history, test


def passes(gate, resolved, total, dates):
    if gate == "raw":
        return resolved > 0
    return dates >= 20 and total > 0 and resolved * 100 >= int(gate) * total


def training_counts(history, strategy):
    result = {}
    for key, g in history.groupby(["weekend", "hour"]):
        ok = g[strategy].notna()
        result[key] = (int(ok.sum()), len(g), g.loc[ok, "date"].nunique())
    return result


def boosted(history, strategy, features):
    """Use the baseline's fixed hyperparameters and only calendar predictors."""
    train = history.dropna(subset=[strategy])
    rows = []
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
        model.fit(train[FEATURES], train[strategy])
        rows.append(model.predict(features[FEATURES]))
    return np.sort(np.column_stack(rows), axis=1)


def accounting(dates, actual, planned, q):
    """Compute bounds over issued plans only. All times arrive in seconds."""
    issued = np.isfinite(planned)
    known = issued & np.isfinite(actual)
    n, k = int(issued.sum()), int(known.sum())
    hits = int((actual[known] <= planned[known]).sum())
    return dict(
        attempts=len(actual),
        issued=n,
        abstained=len(actual) - n,
        resolved=k,
        unknown=n - k,
        on_time=hits,
        test_dates=len(np.unique(dates)),
        issued_dates=len(np.unique(dates[issued])),
        eligible_dates=len(np.unique(dates[known])),
        coverage=hits / k if k else None,
        gap_pp=100 * (hits / k - q) if k else None,
        lower=hits / n if n else None,
        upper=(hits + n - k) / n if n else None,
        mean_planned_min=planned[issued].mean() / 60 if n else None,
        abstention_rate=(len(actual) - n) / len(actual) if len(actual) else None,
        completeness=k / n if n else None,
    )


def score_predictions(test, strategy, predictions, context):
    dates, actual = test.date.to_numpy(), test[strategy].to_numpy()
    for method, matrix in predictions.items():
        for i, q in enumerate(QUANTILES):
            pred = matrix[:, i]
            stats = accounting(dates, actual, pred, q)
            ok = np.isfinite(pred) & np.isfinite(actual)
            e = (actual[ok] - pred[ok]) / 60
            loss = np.maximum(q * e, (q - 1) * e)
            median_error = np.abs(actual[ok] - matrix[ok, 0]) / 60
            in_band = None
            if q == 0.95 and len(e):
                in_band = int(0.93 <= stats["coverage"] <= 0.97)
            yield dict(
                **context,
                method=method,
                q=q,
                **stats,
                pinball_min=loss.mean() if len(e) else None,
                median_mae_min=median_error.mean() if len(e) else None,
                p95_in_band=in_band,
            )


def score_policy(test, strategy, weekend, profile, counts, context, goals=GOALS):
    """Gate the chosen departure hour. Do not search again after suppression."""
    outcomes = test.pivot(index="date", columns="minute", values=strategy)
    dates = np.repeat(outcomes.index.to_numpy(), len(goals))
    for i, q in enumerate(QUANTILES):
        starts = [latest(goal, weekend, profile, i) for goal in goals]
        actual = outcomes.reindex(columns=starts).to_numpy().ravel()
        for gate in GATES:
            planned = [
                60 * (goal - start)
                if start is not None and passes(gate, *counts[weekend, start // 60])
                else np.nan
                for start, goal in zip(starts, goals)
            ]
            stats = accounting(dates, actual, np.tile(planned, len(outcomes)), q)
            if gate == "raw":
                raw = stats["mean_planned_min"]
            mean = stats["mean_planned_min"]
            delta = mean - raw if mean is not None else None
            yield dict(
                **context,
                gate=gate,
                q=q,
                **stats,
                budget_delta_min=delta,
                over_one_min=int(delta > 1) if delta is not None else None,
            )


def evaluate(df):
    scores, policies, cells = [], [], []
    for fold, (history, test) in enumerate(split(df), start=1):
        for strategy in ("local", "via45"):
            profile = lookup(history, strategy)
            counts = training_counts(history, strategy)
            predictions = {
                "hour_table": np.array(
                    [
                        profile.get(key, [np.nan] * len(QUANTILES))
                        for key in zip(test.weekend, test.hour)
                    ]
                ),
                "quantile_gbm": boosted(history, strategy, test[FEATURES]),
            }
            for w, segment in enumerate(("weekday", "weekend")):
                mask = test.weekend.to_numpy() == w
                group = test[mask]
                context = dict(
                    fold=fold,
                    train_end=history.date.max(),
                    test_start=test.date.min(),
                    test_end=test.date.max(),
                    strategy=strategy,
                    segment=segment,
                )
                for h in range(6, 22):
                    n, total, dates = counts[w, h]
                    cells.append(
                        dict(
                            **context,
                            hour=h,
                            train_attempts=total,
                            train_resolved=n,
                            train_dates=dates,
                            completeness=n / total,
                            **{
                                f"pass_{g}": int(passes(g, n, total, dates))
                                for g in GATES[1:]
                            },
                        )
                    )
                selected = {name: pred[mask] for name, pred in predictions.items()}
                scores.extend(score_predictions(group, strategy, selected, context))
                policies.extend(
                    score_policy(group, strategy, w, profile, counts, context)
                )
    return {"walk_scores": scores, "walk_policy": policies, "walk_cells": cells}


def main():
    REPORTS.mkdir(exist_ok=True)
    with threadpool_limits(limits=1):
        reports = evaluate(sample())
    for name, rows in reports.items():
        pd.DataFrame(rows).to_csv(
            REPORTS / f"{name}.csv", index=False, float_format="%.9g"
        )
        print(f"{name}.csv — {len(rows)} rows")


if __name__ == "__main__":
    main()
