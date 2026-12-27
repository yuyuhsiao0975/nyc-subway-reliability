# Measuring a commute against a deadline

For a weekday 09:00 arrival at Times Sq, can a rider at Columbia switch from the 1 to the 2 or 3 at 96 St and leave later? The analysis separates three quantities.

| Question | Statistic | Observations included |
| --- | --- | --- |
| Which route was faster from the same start? | Direct duration minus transfer duration | Only starts with both outcomes |
| How much time should each route allow? | Historical P50, P80 or P95 | All available outcomes for that route and departure hour |
| Did the suggested start meet a deadline? | On-time count divided by known outcomes, plus bounds for missing trips | Exact starts selected using earlier dates |

The [dashboard](docs/index.html) uses all 20 weeks for descriptive trip planning. Its backtest panels use past-only rules. Travel time runs from being ready on one platform to arrival on another. Walks are fixed inputs. The study measures arrival risk without comparing trains to a published timetable.

## 1. Build the event record

[Subway Data NYC](https://subwaydata.nyc/) supplies daily trip and stop journals. Its [reconstruction method](https://subwaydata.nyc/how-it-works) uses a station's last forecast before removal from the feed. The timestamp can differ from actual door times. No live routing, real passenger counts, or historical Google Maps forecasts enter the analysis.

The [original manifest](data/baseline_audit.csv) covers August 3 through December 20, 2026, with 100 weekdays and 40 weekend days. Public holidays retain their calendar day type. All 140 downloaded archives matched the recorded SHA-256 values, totaling 179,138,560 compressed bytes. The [daily comparison](reports/archive_check.csv) and [archive audit](ARCHIVE.md) document the independent replay and cache checks.

The [station table](data/stations.csv) stores the southbound GTFS IDs and reference coordinates. Corresponding northbound platforms use the same station coordinates for the speed check. The extended event cache covers 13 stations in both directions.

| Station group | Southbound | Northbound | Use |
| --- | --- | --- | --- |
| 125 St, Columbia, 110 St, 103 St | 116S–119S | 116N–119N | Downtown origins and uptown destinations |
| 96 St | 120S | 120N | Transfer in either direction |
| 72 St | 123S | 123N | Endpoint or second downtown transfer |
| Times Sq and Penn Station | 127S, 128S | 127N, 128N | Downtown destinations and uptown origins |

Before joining on `trip_uid`, exclude every trip sharing a duplicated identifier in the daily network file. The ten affected trip rows did not belong to the selected routes. For routes 1, 2 and 3, require direction 1 with an S platform or direction 0 with an N platform. Across the extended corridor, 11,235 calls had inconsistent direction labels. Their exclusion adds uncertainty, especially on the return trip.

The [downtown SQL](sql/corridor.sql) and [independent parser](src/archive_check.py) flag duplicate calls at a trip and stop, missing timing inputs, stale events and negative dwell. Freshness is `marked_past − departure` in seconds, using arrival when departure is missing. The original rule accepts values from −90 to +300, inclusive. A retained call can still lack a required departure or arrival. An excluded origin call can lengthen the apparent wait.

## 2. Replay a fixed decision

Localize 06:00 on each date in `America/New_York`, then add elapsed seconds to produce 960 platform-ready minutes through 21:59. This handles the daylight-saving time change. Each of 12 station pairs contributes 134,400 starts per direction. The combined grid has 3,225,600 directional starts before applying route alternatives. Long headways affect more simulated minutes. This uniform grid does not estimate actual rider volumes.

1. **Choose by departure.** Board the first eligible train departing at or after readiness. Break exact ties by trip UID. Assume space to board. The 2 and 3 retain their line labels even when making local stops.
2. **Downtown.** Board the same 1 for all strategies. Stay on it or commit to changing at 96 St. For Times Sq and Penn Station, also evaluate a change at 72 St. At the chosen station, take the first 2 or 3 after at least 15, 45 or 90 seconds from arrival. The primary comparison uses 45 seconds.
3. **Uptown.** From an N platform, board the first 1 directly or the first 2 or 3 and then the first eligible 1 at 96 St. These paths share a starting minute and may board different trains. A train leaving exactly at transfer readiness qualifies.
4. **Preserve missing trips.** Once a train is selected, never skip it based on its eventual arrival. Mark a path unresolved for a missing required event, a wait above 3,600 seconds after readiness, or a leg implying more than 100 km/h using straight-line haversine distance. The direct ride uses the end-to-end check. A separate [intermediate check](reports/intermediate_sensitivity.csv) excluded [seven starts](reports/intermediate_flags.csv) on October 6 without changing the weekday 08:00 result.
5. **Measure elapsed time.** Subtract platform readiness from destination arrival. This includes initial wait, riding and connection time. For each paired comparison, record strict wins, ties, mean saving and the fraction where switching adds more than 300 seconds. The [three-way comparison](reports/same_train.csv) restricts both transfer options to starts with all three outcomes.

The [downtown](reports/south_routes.csv) and [uptown](reports/north_routes.csv) tables cover all station pairs. Only Columbia ↔ Times Sq receives a formal deadline evaluation. See [the route extensions](EXTENSIONS.md) for same-minute comparisons and the [retrospective deadlines](reports/extension_deadlines.csv) for the two directions.

## 3. Account for gaps

Of 134,400 downtown Columbia → Times Sq starts, 110,338 had both the direct and 96 St outcomes on 132 dates. Pairing reached 92,497/96,000 on weekdays and 17,841/38,400 on weekends. The [daily calendar](reports/calendar.csv) classifies the first missing step in each unresolved pair, then distinguishes missing destination arrivals. Counts sum to 960 per day. A blank maximum wait means that no wait could be measured.

The [predeclared](ANALYSIS_CHOICES.txt) wider window of −180 to +600 seconds added 1,200 pairs and lost 351 by changing the first eligible train. The [sensitivity analysis](reports/archive_sensitivity.csv) moved weekday 08:00 mean savings from 2.31 to 2.32 minutes. Weekend pairing rose only from 46.46% to 47.01%. The original rule remains the reference.

The [station counts](reports/station_calls.csv) show nearby routes and stops. [Dated MTA records](SERVICE.md) add context on [89 dates](data/service_evidence.csv). An order or alert can overlap a gap without explaining it. Unresolved outcomes keep an unknown cause. The records never determine boarding, prediction, eligibility or imputation. An unannotated day provides no evidence that service was normal.

## 4. Estimate time and assess reliability

**Hourly distributions.** Use the smallest observed duration whose empirical cumulative probability reaches the requested percentile. Each strategy pools weekdays or weekends by departure hour. The named weekday's contextual median uses the same inverse empirical CDF on that day alone, replacing the former truncated midpoint. It does not set the pooled budget. The displayed buffer subtracts P50 from the chosen percentile before rounding. The separate [initial-wait table](reports/station_wait_seconds.csv) retains pandas linear interpolation for its P95, sample standard deviation and the number of observed waits. At Columbia on weekdays at 08:00, median initial wait was 103 seconds and P95 was 295.05 seconds.

**Paired effects.** The [OLS model](reports/paired_ols.csv) regresses minutes saved on weekend status, a peak flag and their interaction. Peak windows are 07:00–09:59 and 16:00–18:59 on both day types. CR1 standard errors cluster by date with a t reference on 131 degrees of freedom. The estimated weekday off-peak saving was 1.47 minutes, with a 0.51-minute peak increment. The model describes associations and explains about 5.8% of the variation. [Observed transfer wait bins](reports/observed_wait.csv) describe outcomes after boarding and are unavailable to a departing rider.

**Resampling.** The [date bootstrap](reports/day_bootstrap.csv) samples 100 whole weekdays with replacement 1,000 times, using seed 123 and retaining all matched minutes on each sampled date. The weekday 08:00 mean saving of 2.31 minutes has a 95% percentile interval of 2.15–2.46 minutes. Its separate tail contrast subtracts one strategy's P95 from the other's on matched records. Whole dates capture shared trains within a day. Systematic feed errors and dependence across days remain sources of uncertainty.

**Original scorecard.** Fit on 12 weeks through October 25, validate through November 22, then refit on 16 weeks and evaluate November 23–December 20. The [model scores](reports/model_scores.csv) compare hourly empirical quantiles with gradient boosting using only minute, day of week and weekend status. Fit a model per strategy and quantile, with 65 iterations, learning rate 0.08, 12 leaves, minimum leaf size 240, L2 regularization 2, seed 27 and early stopping disabled. Sort each row's forecasts to resolve crossings. Coverage counts durations at or below the unrounded prediction. Mean absolute error evaluates the median, while pinball loss penalizes underestimates more heavily at high quantiles.

**Deadline decisions.** The [original backtest](reports/deadline_backtest.csv) evaluates 56 goals per day from 08:00 to 21:45. It uses the hourly rule below on the first 16 weeks and replays the chosen start in each test day. The 09:00 and 10:00 subsets are already included. This diagnostic retains low-support cells. The [equal-start table](reports/same_start_0900.csv) separately compares the two strategies at identical minutes. Nearby deadlines can share a train.

**Six retrospective windows.** Start with eight weeks and add two weeks after each two-week evaluation. Folds overlap the original analysis dates. The [forecast rows](reports/walk_scores.csv) report coverage, signed gap in percentage points, losses and eligible dates. The [training cells](reports/walk_cells.csv) drive the [deadline policies](reports/walk_policy.csv), which compare unfiltered results with 85%, 90% and 95% completeness and at least 20 contributing dates. Each strategy can withhold a recommendation independently. The 90% rule withheld all 1,344 weekend requests per strategy at P95. See [walk-forward results](WALKFORWARD.md) for budgets, limits and pooling.

When a rule withholds a plan, count one abstention. When it issues a plan with a missing trip, count one unknown. Coverage uses known outcomes. The lower and upper bounds divide on-time and on-time-plus-unknown counts by issued plans. They express uncertainty due to missingness. A rate with a zero denominator is blank.

## 5. Read the dashboard

**Work backward.** Subtract exit and check-in minutes from the requested destination deadline. For each strategy, try subway allowances from 1 through 90 whole minutes. Use the resulting platform-ready hour for each candidate. Choose the latest supported minute whose hourly percentile in seconds fits the allowance. Check the selected hour for at least 90% resolved starts on 20 or more distinct dates before showing advice. Subtract the entry walk last. For a weekday 09:00 appointment with six minutes in and nine minutes out, the direct and 96 St door times are 08:22 and 08:24.

**Compare at one hour.** The budget slider sets a shared platform-ready minute by subtracting the allowance from the platform deadline. Use the hour containing that minute for both routes. Estimate risk as the share of each route's resolved trips taking strictly longer than the allowance. Use matched starts in that hour for paired savings. The chart highlights this common hour and leaves gaps where support is low. Descriptive tables retain available values. The planner checks each suggested departure against its own hour.

For example, the weekday 08:21 platform deadline yields P95 starts at 07:58 on the 1 and 08:00 via 96 St. A 20-minute slider setting compares both routes in the 08:00 hour, because the shared start is 08:01. Increasing that allowance to 22 minutes shifts the comparison to the 07:00 hour. The suggested departures remain unchanged.

**Estimate an annual scenario.** Choose a weekday platform hour and fixed entry and exit walks separately for each direction. Require at least 90% paired starts and at least 20 dates with matches in every included direction. For each strategy and direction, use the matched mean duration in minutes. Compute annual hours as `days × sum(mean trip minutes + entry minutes + exit minutes) / 60` across the selected directions. Apply the same walks to both strategies. The walks affect total hours and cancel from the difference. Independent directional replays allow distinct outbound and return patterns. With 200 weekday morning trips at 08:00 via 96 St, the one-way mean saving is about 7.7 hours. The 17:00 return has only 84.7% paired support, so that hour cannot support a two-way estimate.

## 6. Trace the files

| Source | Contents |
| --- | --- |
| [Original focal grid](data/focal_replays.csv.gz) | Date and minute since midnight, waits and elapsed seconds. Blank values are unresolved. `to96` includes the initial wait. `at96wait` includes the 45-second connection minimum. |
| [72 St grid](data/focal_72.csv.gz) and [uptown grid](data/focal_north.csv.gz) | Match on date and minute. `via` denotes 96 St and `alt` denotes 72 St. Numeric suffixes are connection minima in seconds. |
| [Original profiles](data/profiles.json) and [hourly table](reports/profiles.csv) | Southbound route distributions for direct and 96 St policies. |
| [Downtown profiles](data/south.json) and [uptown profiles](data/north.json) | Dashboard lookup by platform pair, day type and hour. Includes elapsed-second percentiles, cumulative counts for 0–90 minutes, day-specific medians and matched means. |
| [Pairing summary](reports/paired_comparison.csv) | Strategy-specific matched results. The `all_common` rows compare 15, 45 and 90 seconds at 96 St using the same complete starts. |
| [Review](REVIEW.md) and [reproduction guide](README.md) | Baseline differences, tests, commands and release scope. |

### Comparing starting stations

The annual page also solves a separate weekday P95 deadline for four home stations. It reuses the work station, exit allowance and connection minimum. Edit each home walk or copy the downtown entry allowance to all four. Each route uses its own latest feasible platform minute and support gate. This descriptive comparison does not feed the annual paired means.
