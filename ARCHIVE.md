# What changed when we reopened the daily archives?

All 140 [Subway Data NYC](https://subwaydata.nyc/programmatic-access) journals matched their original SHA-256 fingerprints. The 179,138,560 compressed bytes span August 3 through December 20, 2026. The original filter reproduced every daily count of retained calls and paired starts. Across the 134,400 Columbia → Times Sq starts, all seven elapsed-time fields matched the frozen file, including missing values.

Widening the freshness window had little effect on the weekday morning result. It left more than half of weekend starts unresolved. We kept the original rule for the dashboard.

## A second freshness screen

For each stop, subtract the reported departure time from the time the feed first marked the stop past. Use arrival if departure is absent. The original window was −90 to +300 seconds. We specified a wider window of −180 to +600 seconds before this comparison. Both include their endpoints. The replay always uses the first eligible train, a 45-second transfer at 96 St and the same hourly sampling grid.

| Segment | Original pairs | Wider pairs | Original / wider mean saved | Original / wider share faster |
| --- | ---: | ---: | ---: | ---: |
| All 134,400 starts | 110,338 | 111,187 | 1.37 / 1.38 min | 76.8% / 76.7% |
| 6,000 weekday starts at 08:00–08:59 | 5,801 | 5,831 | 2.31 / 2.32 min | 89.5% / 89.6% |
| 38,400 weekend starts | 17,841 | 18,050 | −0.14 / −0.11 min | 56.7% / 57.2% |

Across the original eight southbound platforms, 356,251 of 377,933 stop calls passed the original screen. The wider screen retained 359,151. The fraction excluded fell from 5.74% to 4.97%. These fractions weight each stop call equally. The daily report also gives each date's fraction.

The wider screen added 1,200 paired starts and lost 351. An earlier departure can become eligible, then lack a usable destination time. The simulation keeps that choice. Restricting both runs to the 5,787 shared weekday 08:00 starts, the mean saving was 2.319 minutes under the original rule and 2.325 minutes under the wider one. A shared start can still use a different train under each rule.

## Two patterns in weekend gaps

A call here means a recorded stop event. Daytime counts use New York local times from 06:00 inclusive to 22:00 exclusive, based on reported departure or, if missing, arrival. A recorded event can fail the freshness check. A retained event may still lack one of the arrival or departure fields needed for a specific trip.

- On September 19, October 3, 10 and 31, and November 1 and 8, there were zero recorded daytime southbound 1 calls at 125 St, Columbia and 110 St. At 96 St, 107 to 149 daytime 1 calls per day passed the screen. There was no usable initial train for any simulated Columbia start on those dates. Maximum observed initial wait is blank for these six dates. The original audit filled those missing maxima with zero.
- On December 12, the feed recorded many Times Sq calls that failed the screen. The next station showed far more usable events on all three routes. Relaxing the rule raised the day's paired starts from 127 to 134 out of 960.

| December 12, southbound | Times Sq usable / recorded | Penn Station usable / recorded |
| --- | ---: | ---: |
| 1 | 14 / 118 | 116 / 118 |
| 2 | 11 / 81 | 77 / 80 |
| 3 | 9 / 79 | 80 / 80 |

These comparisons locate gaps in the journals. They cannot distinguish a skipped stop, altered service or a feed problem on their own. The [calendar](reports/calendar.csv) tracks unresolved starts separately from known outcomes. The weekend paired share moved from 46.46% to 47.01%, far below the 90% display threshold.

## Direction and event integrity

The extension covers directional platform IDs 116 through 128. A southbound trip must have direction 1 and an S platform. A northbound trip must have direction 0 and an N platform. Among route 1, 2 and 3 calls at these stations, 9,377 N-platform records had a southbound trip label and 1,858 S-platform records had a northbound trip label. We exclude all 11,235 mismatches. This can remove legitimate events if a direction label is wrong. The return prototype needs particular caution. The journal alone cannot settle which field is correct.

We exclude every duplicate trip identifier before the join, including collisions with another route. The 10 duplicated trip rows in the full journals included none of the selected routes. Repeated calls at a single trip and platform are ambiguous. We next exclude missing timing inputs, out-of-window events and negative dwell, in that order. Missing downstream observations remain missing after selecting a train.

## Files and reproduction

| File | Contents |
| --- | --- |
| [Frozen audit](data/baseline_audit.csv) | Supplied SHA-256 fingerprints and counts, retained verbatim |
| [Daily comparison](reports/archive_check.csv) | Daily input checks, screen counts and drop fractions for the original eight platforms, focal matches gained and lost, and direction conflicts across all 26 platforms |
| [Station calls](reports/station_calls.csv) | 140 dates × 26 platforms × 3 routes. All-day call counts include zero combinations. Daytime counts use the local window above. A route can have no scheduled service at a platform. |
| [Sensitivity](reports/archive_sensitivity.csv) | Each screen's paired results, plus results for the intersection of matched starts. Savings are local duration minus transfer duration. |
| [Tests](tests/test_archive_check.py) | Offline boundary, direction, cache and report checks |

With the project environment activated, run the following commands from the repository root. Fetching is required only when the raw journals are absent.

```bash
python -m src.fetch
python -m src.archive_check
python -m unittest discover -s tests -p 'test_archive_check.py' -v
```

The independent parser reproduces the SQL screening rules in pandas and feeds the original replay function. The input must match the frozen fingerprint before reading a cache or building a new one. Each daily cache records the journal hash, extraction code and settings fingerprint, dependency versions and Parquet checksum. Use `python -m src.archive_check --force` to reread every archive. Raw files and cached tables stay outside the release.
