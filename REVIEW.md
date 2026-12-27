# Code review and regression checks

## Reproduction before changes

The supplied Explorer matched the built page. An isolated run reproduced the CSVs and HTML byte for byte. All nine original tests passed. Only OLS values in `summary.json` differed, by less than 10⁻¹².

The [archive comparison](reports/archive_check.csv) confirms that all 140 downloaded files matched the [original SHA-256 manifest](data/baseline_audit.csv). The independent stop filter reproduced each day's drop rate and paired count. All 134,400 focal starts matched the frozen replay across seven duration and wait fields, including missing values.

## Findings and changes

| Severity | Finding and impact | Change and regression check |
| --- | --- | --- |
| High | Existing archives bypassed verification. SQL, station and replay changes could leave stale results. | Check all archive digests. Version the replay cache and verify extended event tables. [Tests](tests/test_archive_check.py) exercise corrupt tables, changed filters and input drift. |
| High | Row counts missed invalid minutes. Partial rebuilds could overwrite the audit. | Validate every grid key and protect the full-period audit. [Integrity tests](tests/test_integrity.py) inject a duplicate and a 22:00 start. |
| High | Empty segments could disappear. Missing plans could inflate unresolved counts. | Reject incomplete holdout inputs. [Walk-forward tests](tests/test_walkforward.py) distinguish withheld advice from unknown outcomes and retain an empty weekend segment. Changing future trip times leaves planned minutes unchanged. |
| Medium | Six days without observed waits showed zero-second maxima. | Only count columns receive zeros. Compare [daily maxima](reports/archive_audit.csv) with the focal replay and reconcile 960 starts per day in the [calendar](reports/calendar.csv). |
| Medium | Day-specific medians used a truncated midpoint. | Using the inverse empirical CDF changed 306 contextual medians. Saturday at 15:00 via 96 St changed from 1,199 to 1,196 seconds. Pooled budgets stayed unchanged. |
| Medium | One missing plan hid all routes. Comparisons always followed the local plan’s hour. | Show availability separately. Anchor risk and paired statistics to a common start. Check the 08:21 weekday deadline with suggested starts of 07:58 and 08:00. |
| Medium | Reordered rows could swap strategy labels. Map selection lost focus. Charts relied on hover. | Match results by strategy. Check Enter and Space selection, retained focus, readable chart text and small-screen controls. |

## Release checks for the Columbia → Times Sq example

- **Weekday 08:00–08:59, 45-second connection.** Of 110,338 [matched starts](reports/paired_comparison.csv), 5,801 fall in this hour. The transfer wins 5,194 (89.5%) and saves 2.31 minutes on average.
- **09:00 deadline, P95.** The [four-week test](reports/deadline_backtest.csv) gives 20/20 on time from 08:37 on the 1 and 18/20 from 08:39 via 96 St. With six minutes in and nine minutes out, the planner should show 08:22 and 08:24 at the door.
- **Weekend 09:00.** Withhold both suggestions. In the relevant hour, the local resolves 1,018 of 2,400 starts across 19 dates and the transfer resolves 1,097 across 20. The gate requires at least 90% completeness and 20 dates.
- **Train choice.** [Route fixtures](tests/test_alternatives.py) check that the 72 St option shares the original 1, respects the connection cutoff and cannot skip a selected train with a missing arrival. The return uses separate northbound platforms and reversed stop order.

## Remaining uncertainty

Seven starts on October 6, 21:32–21:38, pass the direct end-to-end speed check but imply only 98 seconds from 96 St to Times Sq. [Excluding these starts](reports/intermediate_sensitivity.csv) reduces the paired count to 110,331 and leaves the weekday 08:00 result unchanged. The original rule remains the reference.

The [wider freshness window](reports/archive_sensitivity.csv) gains 1,200 pairs and loses 351 because reinstating an earlier train can change which trip is selected. Weekend completeness rises only from 46.46% to 47.01%. [Dated MTA evidence](SERVICE.md) supplies context. Individual gaps still have unknown causes.
