# Where to change and how to get back

**Switching at 96 St saved an average of 2.31 minutes on weekday mornings. Waiting until 72 St added 0.28 minutes on average.** Both comparisons start on the same 1 as the direct rider. For the separately simulated return, the transfer and direct routes often tied.

These are retrospective extensions to the Columbia ↔ Times Sq study. They reuse the original dates. The added comparisons provide no new independent test period.

## Same start, different routes

The full sample contains 6,000 possible starts in each selected weekday hour across 100 days. Compare a transfer with staying on the 1 only when both outcomes can be reconstructed. Positive savings favor the transfer. The last column counts losses strictly greater than five minutes.

| New York platform hour | Transfer | Matched starts | Mean saved | Faster | Ties | Over 5 min slower |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Downtown 08:00–08:59 | 96 St | 5,801 | +2.31 min | 89.54% | 19 | 24 (0.41%) |
| Downtown 08:00–08:59 | 72 St | 5,815 | −0.28 min | 49.41% | 47 | 126 (2.17%) |
| Uptown 17:00–17:59 | 96 St | 5,082 | +1.29 min | 45.02% | 2,293 | 256 (5.04%) |

On the [5,794 starts with all three downtown outcomes](reports/same_train.csv), changing at 96 St beat changing at 72 St 4,167 times. They tied 1,624 times. Changing at 72 St won three times. Each strategy commits before the next train is known. This comparison never selects the fastest trip after the fact.

The evening return has a median saving of **zero** and only 84.7% paired completeness. This falls below the display threshold for a paired annual estimate. The 17:00 hour illustrates why a morning gain cannot simply be doubled.

## Different start times for the same deadline

Fit each strategy's weekday hourly P95 on the first 16 weeks, through November 22. Search backward using whole minutes and the hour of the candidate platform start. Replay that exact minute on each of the final 20 weekdays, November 23 to December 20, 2026. The 45-second transfer margin and the 90% completeness and 20-date cutoffs were fixed in advance.

| Deadline | Route | Platform by | On time / known | Unknown | Bounds over 20 days |
| --- | --- | --- | ---: | ---: | ---: |
| 09:00 Times Sq | Stay on 1 | 08:37 | 20 / 20 | 0 | 100%–100% |
| 09:00 Times Sq | 96 St | 08:39 | 18 / 20 | 0 | 90%–90% |
| 09:00 Times Sq | 72 St | 08:36 | 19 / 20 | 0 | 95%–95% |
| 18:00 Columbia | Stay on 1 | 17:32 | 12 / 12 | 8 | 60%–100% |
| 18:00 Columbia | 96 St | 17:33 | 15 / 17 | 3 | 75%–90% |

The two return intervals overlap. The direct route’s 12 observed successes leave eight days unresolved. Both strategies passed the support rule in training, when 4,332 of 4,800 direct and 4,397 of 4,800 transfer starts were available in the 17:00 hour. Across all 20 weeks, the direct route fell to 5,335 of 6,000 (88.9%). The interactive explorer uses the full sample, so it withholds a direct departure estimate in that hour.

### All 56 deadlines per weekday

The 08:00–21:45 sweep at 15-minute intervals already includes the named deadlines above. All 1,120 requests per strategy passed the training gate, so raw and gated results agree. The average planned time covers every issued request, including those with unknown outcomes.

| Direction | Route | Mean plan | On time / known | Unknown | Observed rate | Bounds |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Downtown | Stay on 1 | 24.18 min | 1,039 / 1,076 | 44 | 96.56% | 92.77%–96.70% |
| Downtown | 96 St | 23.86 min | 1,049 / 1,102 | 18 | 95.19% | 93.66%–95.27% |
| Downtown | 72 St | 26.43 min | 1,060 / 1,097 | 23 | 96.63% | 94.64%–96.70% |
| Uptown | Stay on 1 | 25.21 min | 1,010 / 1,048 | 72 | 96.37% | 90.18%–96.61% |
| Uptown | 96 St | 27.21 min | 1,035 / 1,081 | 39 | 95.74% | 92.41%–95.89% |

The downtown 72 St rule allowed 2.57 more minutes on average than the 96 St rule. Compare punctuality alongside that time cost. The bounds assign all unknowns to failure or success. They do not measure sampling uncertainty, and nearby requests share trains.

## Reproduction and route rules

- **Downtown.** Board the first usable 1 at Columbia. Stay on it or change at the selected station to the first 2 or 3 departing at least 45 seconds after arrival. The 72 St option applies only to Times Sq and Penn Station. The detailed tables also include 15- and 90-second alternatives.
- **Uptown.** Use northbound platforms. At Times Sq, board the first usable 1 directly or take the first usable 2 or 3 to 96 St and then the first eligible 1 to Columbia. The strategies share a platform-ready minute and can board different initial trains. A missing required arrival leaves the trip unresolved.
- **Offline run.** Run `python -m src.extensions_eval` using the packaged focal replays for the original corridor, 72 St and the northbound return. The code validates date and minute grids and joins the southern files one-to-one. The [deadline table](reports/extension_deadlines.csv) stores one row per direction, strategy, deadline set and gate. Named transfer rows repeat the full-period paired comparison for both gates. Use one gate only when reading these columns. Times are in New York local time and rates are fractions.
- **Other station pairs.** See the [downtown](reports/south_routes.csv) and [uptown](reports/north_routes.csv) hourly profiles. The deadline evaluation here is limited to the Columbia ↔ Times Sq pair.
