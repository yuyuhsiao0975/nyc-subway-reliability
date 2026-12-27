"""Retrospective weekday comparisons of the two transfer points and the return."""

import pandas as pd

from .analyze import END_DEV, lookup, sample
from .profiles import DAYS, REPORTS, ROOT, fields, validate_grid
from .walkforward import GOALS, score_policy, training_counts

SCENARIOS = {
    "downtown": (540, ("local", "via45", "alt45")),
    "uptown": (1080, ("local", "via45")),
}


def downtown():
    alternate = pd.read_csv(ROOT / "data/focal_72.csv.gz")
    validate_grid(alternate)
    return sample().merge(alternate, on=["date", "minute"], validate="one_to_one")


def uptown():
    result = fields(pd.read_csv(ROOT / "data/focal_north.csv.gz"))
    validate_grid(result)
    return result


def paired(df, strategy, hour):
    """All 20 weeks, matching transfer and direct at the same platform minute."""
    if strategy == "local":
        return {}
    group = df[(df.weekend == 0) & (df.hour == hour)]
    complete = group.dropna(subset=["local", strategy])
    diff = complete.local - complete[strategy]
    losses = int((diff < -300).sum())
    return dict(
        pair_hour=hour,
        pair_attempts=len(group),
        paired=len(diff),
        paired_dates=complete.date.nunique(),
        saved_min=diff.mean() / 60 if len(diff) else None,
        pair_median_min=diff.median() / 60 if len(diff) else None,
        paired_wins=int((diff > 0).sum()),
        paired_ties=int((diff == 0).sum()),
        transfer_win=(diff > 0).mean() if len(diff) else None,
        lose_over_5=losses,
        lose_over_5_rate=losses / len(diff) if len(diff) else None,
    )


def clock(minute):
    return f"{minute // 60:02d}:{minute % 60:02d}"


def evaluate(df, direction):
    """Keep descriptive paired outcomes separate from prior-only plan selection."""
    target, strategies = SCENARIOS[direction]
    weekdays = df[df.weekend == 0]
    history = weekdays[weekdays.date <= END_DEV]
    test = weekdays[weekdays.date > END_DEV]
    for strategy in strategies:
        profile = lookup(history, strategy)
        counts = training_counts(history, strategy)
        for label, goals in (("quarter_hours", GOALS), (clock(target), [target])):
            context = dict(
                direction=direction,
                strategy=strategy,
                deadline=label,
                segment="weekday",
                train_end=END_DEV,
                test_start=DAYS[112],
                test_end=DAYS[-1],
            )
            for row in score_policy(test, strategy, 0, profile, counts, context, goals):
                if row["gate"] not in ("raw", "90") or row["q"] != 0.95:
                    continue
                if len(goals) == 1:
                    if row["issued"]:
                        start = target - int(row["mean_planned_min"])
                        resolved, total, dates = counts[0, start // 60]
                        row.update(
                            platform_minute=start,
                            platform_time=clock(start),
                            train_resolved=resolved,
                            train_attempts=total,
                            train_dates=dates,
                        )
                    row.update(paired(df, strategy, target // 60 - 1))
                yield row


def main():
    rows = list(evaluate(downtown(), "downtown"))
    rows.extend(evaluate(uptown(), "uptown"))
    REPORTS.mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(
        REPORTS / "extension_deadlines.csv", index=False, float_format="%.9g"
    )
    print(f"extension_deadlines.csv — {len(rows)} retrospective rows")


if __name__ == "__main__":
    main()
