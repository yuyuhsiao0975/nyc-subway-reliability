# Would the departure rule hold up over time?

For the Columbia → Times Sq trip, the hourly P95 estimates covered **95.06%** of known weekday starts on the 1 and **94.79%** via 96 St. Both fell to roughly 90% in the first two-week window. The averages hide that variation. Weekend evidence was too sparse to support departure guidance in any window.

These are retrospective robustness checks. Some dates also appear in the original [four-week scorecard](reports/model_scores.csv). Its split, estimates and [deadline results](reports/deadline_backtest.csv) remain separate. The two evaluations share data and do not constitute independent replications.

## Forecasts for every platform minute

Each row below pools the six test windows, covering 57,600 potential weekday starts per strategy. The denominator for coverage and losses includes only resolved trips. The average forecast includes every issued prediction, even when the trip outcome is missing.

| Strategy | Method | P95 hits / resolved | Coverage | P95 forecast | P95 pinball loss | P50 MAE |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Stay on 1 | Hour table | 52,835 / 55,578 | 95.06% | 23.88 min | 0.642 min | 2.184 min |
| Switch at 96 St | Hour table | 53,573 / 56,519 | 94.79% | 23.95 min | 0.733 min | 2.818 min |
| Stay on 1 | Quantile boosting | 52,806 / 55,578 | 95.01% | 23.94 min | 0.651 min | 2.151 min |
| Switch at 96 St | Quantile boosting | 53,547 / 56,519 | 94.74% | 24.08 min | 0.742 min | 2.786 min |

Boosting slightly reduced the mean absolute error of the median forecast, while its P95 loss was higher on both weekday routes. Each hourly strategy fell inside the predeclared 93%–97% descriptive band in four of six weekday windows. Values are compared before rounding. The range across windows was 90.01%–97.02% on the 1 and 90.64%–97.09% via 96 St.

There were no resolved weekend transfer outcomes among 3,840 starts from October 26 to November 8. The corresponding row has blank coverage and a 0%–100% bound. Just 60 weekend starts resolved on the 1 in that window. Missing records prevent attributing these gaps to a particular disruption.

## Which deadline requests could receive advice?

For each test day, request 56 deadlines from 08:00 through 21:45 at 15-minute intervals. Find the latest whole-minute start in the preceding 90 minutes that covers the departure hour's empirical quantile. Check that selected hour's training support. If it falls short, withhold the suggestion. Leave the rider's start unchanged after the selection. Score the exact chosen minute against the deadline.

| P95 policy | Requests | Withheld | Unknown after advice | On time / known | Observed | Missingness bounds | Mean plan |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Weekday · stay · 90% | 3,360 | 0 | 127 | 3,100 / 3,233 | 95.89% | 92.26%–96.04% | 24.37 min |
| Weekday · switch · 90% | 3,360 | 0 | 61 | 3,154 / 3,299 | 95.60% | 93.87%–95.68% | 24.37 min |
| Weekend · stay · 90% | 1,344 | 1,344 | 0 | — | — | — | — |
| Weekend · switch · 90% | 1,344 | 1,344 | 0 | — | — | — | — |
| Weekend · stay · unfiltered | 1,344 | 0 | 972 | 346 / 372 | 93.01% | 25.74%–98.07% | 32.53 min |
| Weekend · switch · unfiltered | 1,344 | 0 | 940 | 373 / 404 | 92.33% | 27.75%–97.69% | 34.91 min |

The primary gate requires at least 90% complete training starts and at least 20 distinct training dates with a resolved trip in the same hour, day type and strategy. The 85% sensitivity rule yielded the same decisions. The 95% rule withheld 400 weekday P95 requests on the 1, leaving 2,742 on time among 2,864 resolved trips and 96 unknown. It kept every weekday transfer request. All three gates withheld every weekend request. No gated mean exceeded the corresponding unfiltered mean by more than one minute. A change in the mean reflects which deadlines remained eligible. No threshold was optimized on the results.

## Reproduce and check the denominators

Run `python -m src.walkforward` in the environment described in [README](README.md). Each fold adds 14 days to a training set beginning August 3, 2026, starting with eight weeks through September 27. Test windows are consecutive and non-overlapping from September 28 through December 20. Refit the empirical hour tables and the same fixed quantile boosting models as the original study before each window. The predictors for boosting are platform minute, day of week and weekend status. The history for each strategy uses all of its own available outcomes.

- [Forecast scores](reports/walk_scores.csv) contain 144 rows across six folds, two strategies, two day types, two methods and P50/P80/P95. Each hit counts a duration at or below the unrounded forecast. For signed error `e = actual − forecast` in minutes, pinball loss averages `max(q × e, (q − 1) × e)`. The `median_mae_min` column shows mean absolute error of the P50 forecast for the same evaluable cases. The `p95_in_band` flag applies only to evaluable P95 rows.
- [Deadline results](reports/walk_policy.csv) contain 288 rows across six folds, two strategies, two day types, four gates and three percentiles. The `raw` diagnostic ignores completeness and date cutoffs. A missing feasible start always counts as an abstention. `budget_delta_min` compares each mean plan with the same fold's raw strategy, day type and percentile. The `over_one_min` flag marks an increase greater than one minute.
- [Training support](reports/walk_cells.csv) records the number of attempted and resolved minutes, distinct contributing training dates and each gate's decision for all 384 fold, strategy, day type and hour combinations.

In both evaluation files, `attempts = abstained + issued` and `issued = resolved + unknown`. The abstention rate divides abstentions by requests. Completeness divides resolved outcomes by issued predictions. The date counts track all test dates, dates with at least one issued prediction, and dates with at least one evaluable result (`eligible_dates`). Coverage is `on_time / resolved`, and `gap_pp` is 100 times coverage minus the target fraction, i.e. `100 × (coverage − q)`. The bounds assign every unknown issued case first to failure, then to success. Both use the issued denominator. Undefined rates are blank. Pool by summing the relevant counts before division. Minutes and deadlines often share a train, so these bounds describe missingness and do not quantify sampling uncertainty.
