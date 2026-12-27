"""Account for every unresolved focal start without inferring cancellations."""

import numpy as np
import pandas as pd

from .analyze import sample
from .prepare import ROOT, REPORTS, min_elapsed

STAGES = [
    "no_board",
    "no_96_arrival",
    "no_connection",
    "both_finals_missing",
    "local_missing",
    "transfer_missing",
    "paired",
]


def classify(d):
    """Assign first observed failure, then distinguish missing destination legs."""
    paired = d.local.notna() & d.via45.notna()
    stages = np.select(
        [
            d.wait.isna(),
            d.to96.isna(),
            d.at96wait.isna(),
            d.local.isna() & d.via45.isna(),
            d.local.isna(),
            d.via45.isna(),
        ],
        STAGES[:-1],
        default="paired",
    )
    if not np.array_equal(stages == "paired", paired):
        raise ValueError("Resolved trip without required connection")
    return stages


def main():
    d = sample()
    d["stage"] = classify(d)
    counts = pd.crosstab(d.date, d.stage).reindex(columns=STAGES, fill_value=0)
    audit = pd.read_csv(REPORTS / "archive_audit.csv", index_col="date")
    if not counts.paired.equals(audit.paired) or not counts.sum(axis=1).eq(960).all():
        raise ValueError("Daily accounting does not reconcile")
    counts["unresolved"] = 960 - counts.paired
    counts["paired_rate"] = counts.paired / 960
    counts["local_valid"] = audit.local_valid
    counts["via_valid"] = audit.via_valid
    counts["weekend"] = d.groupby("date").weekend.first()
    evidence = pd.read_csv(ROOT / "data/service_evidence.csv", index_col="date")
    counts = counts.join(evidence, validate="one_to_one")
    counts["cause"] = np.where(counts.unresolved > 0, "unknown", "no gaps")
    counts.to_csv(REPORTS / "calendar.csv", float_format="%.8f")
    # Direct stays use the end-to-end rule. Inspect available intermediate arrivals
    # separately, so that losing an intermediate observation never forces a reroute.
    bad = (d.local - d.to96) < min_elapsed("120S", "127S")
    d.loc[bad, ["date", "minute", "local", "to96", "via45"]].to_csv(
        REPORTS / "intermediate_flags.csv", index=False, float_format="%.0f"
    )
    rows = []
    for label, keep in [("end_to_end", ~d.date.isna()), ("intermediate_screen", ~bad)]:
        for segment, sel in [
            ("all", ~d.date.isna()),
            ("weekday_08", d.weekend.eq(0) & d.hour.eq(8)),
        ]:
            x = d[keep & sel].dropna(subset=["local", "via45"])
            diff = x.local - x.via45
            rows.append(
                dict(
                    rule=label,
                    segment=segment,
                    paired=len(x),
                    mean_saved_min=diff.mean() / 60,
                    win=(diff > 0).mean(),
                )
            )
    pd.DataFrame(rows).to_csv(
        REPORTS / "intermediate_sensitivity.csv", index=False, float_format="%.8f"
    )
    print("Daily accounting", counts.groupby("weekend")[STAGES].sum().to_string())


if __name__ == "__main__":
    main()
