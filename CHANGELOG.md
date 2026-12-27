# Changelog

## Portfolio release · December 2026

The study dates and [original deadline test](reports/deadline_backtest.csv) remain fixed. The additional route and time-window analyses reuse the historical period.

### Reproduced and corrected

- Reproduced the original analysis and nine tests before changes. All 140 archive hashes, daily drop rates and 134,400 focal starts matched the reference. See the [code review](REVIEW.md) and [daily verification](reports/archive_check.csv).
- Added archive validation, versioned caches, complete minute-grid checks and safeguards against partial audit replacement. Six days with unobserved initial waits now have blank maxima.
- Applied the empirical quantile rule to day-specific medians. This corrected 306 contextual values while preserving the pooled planning budgets. Equal-start results now use strategy keys, so CSV row order cannot swap labels.
- Separated low-support decisions from unknown trip outcomes. Flagged seven intermediate speed anomalies for [sensitivity analysis](reports/intermediate_sensitivity.csv). The weekday 08:00 result was unchanged.

### Extended the study

- Added [six expanding-window evaluations](WALKFORWARD.md) with coverage, calibration gaps, pinball loss, median errors, budgets, missingness bounds and 85%, 90% and 95% completeness rules.
- Compared [two event freshness windows](reports/archive_sensitivity.csv) and audited [adjacent station calls](reports/station_calls.csv). Linked [89 dates to official records](SERVICE.md) while retaining unknown causes for unresolved trips.
- Added 72 St transfers for downtown trips to Times Sq and Penn Station, plus an independent northbound replay. [Retrospective deadlines](reports/extension_deadlines.csv) distinguish known on-time results, unknown trips and withheld advice.

### Updated the dashboard and release

- Combined the study plan, trip planner, backtests and annual commute calculator in [one offline HTML file](docs/index.html). Added CSV export, a daily completeness calendar, calibration charts, station wait comparisons and adjustable walking times by direction.
- Separated each route's availability and aligned paired statistics with the risk slider's shared start hour. Added keyboard station controls and text tables for chart values.
- Added [locked dependencies](requirements.lock), Python regression tests, browser checks, a [verification workflow](.github/workflows/verify.yml) and an [interview guide](INTERVIEW.md). The [GitHub Pages dashboard](https://yuyuhsiao0975.github.io/nyc-subway-reliability/) uses the same standalone HTML as the offline release.

## Original study

The initial release covered downtown trips on the 1 and the change to the 2/3 at 96 St. It included 140 daily journals in the analysis, 12 station pairs, clustered regression, a date bootstrap, quantile models, a four-week holdout and a standalone explorer.
