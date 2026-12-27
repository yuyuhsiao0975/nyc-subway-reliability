# Subway Lab · The 96 St decision

**If I have a 9 a.m. interview in Times Square, can I leave Columbia two minutes later by switching trains?**

Changing from the 1 to the 2 or 3 at 96 St saved **2.31 minutes** on average during the weekday 08:00 hour. Yet the later start suggested for the transfer missed two of the final 20 weekday deadlines. For an important appointment, I would keep the time as a cushion.

[Open the interactive dashboard](https://yuyuhsiao0975.github.io/nyc-subway-reliability/) · [CI results](https://github.com/yuyuhsiao0975/nyc-subway-reliability/actions/workflows/verify.yml) · [One-page case study](reports/case-study.pdf) · [Methods](METHODS.md) · [Code review](REVIEW.md) · [Interview story](INTERVIEW.md) · [Changelog](CHANGELOG.md)

**Try it offline.** Download or unzip the project and open `docs/index.html` in a browser with JavaScript enabled. GitHub's file viewer shows source code. The dashboard contains its own data, styles and scripts. Only external source links need a connection.

## What happened at 09:00?

I replayed the first eligible downtown 1 at each platform minute. One rider stayed aboard. The other took the first 2 or 3 departing at least 45 seconds after arrival at 96 St. From Columbia to Times Sq, the transfer won **5,194 of 5,801 matched starts** between 08:00 and 08:59 on weekdays (89.5%). The [95% interval for mean savings](reports/day_bootstrap.csv) was 2.15–2.46 minutes, resampling whole dates.

I used the first 16 weeks to set each route's 95th-percentile time budget, then replayed the last four weeks. Each row shows how often the two routes reached the Times Sq platform by 09:00 from the **same** starting minute. Bold counts mark the start chosen by each rule.

| Ready at Columbia | Stay on the 1 | Change at 96 St |
| --- | ---: | ---: |
| 08:35 | 20 / 20 | 20 / 20 |
| 08:37 | **20 / 20** | 19 / 20 |
| 08:39 | 18 / 20 | **18 / 20** |

At 08:39 the two routes had the same on-time count. Leaving later changed the comparison. One day moves either result by five percentage points. See [equal starts](reports/same_start_0900.csv) and [the original deadline test](reports/deadline_backtest.csv).

![Weekday transfer wins, mean savings and paired P95 times by period](reports/weekday.svg)

## Explore the dashboard

| View | Try this |
| --- | --- |
| **Trip planner** | Set a New York deadline from 08:00 to 21:59. Compare P50, P80 and P95, adjust the connection margin or reverse direction. Six minutes to the platform and nine minutes after arrival move the default door times to 08:22 and 08:24. |
| **Backtests** | Compare fixed deadlines, inspect calibration by test window and select a date to see where a trip became unresolved. Explore wait variability across four origins. |
| **Annual commute** | Set actual commute days, hours and walks by direction. Two hundred weekday trips in the 08:00 hour save about 7.7 hours going downtown via 96 St. The calculator replays the return separately. Compare all four home stations against one work deadline with a different entry walk at each station. |
| **Study plan** | Follow the interview example through the assumptions, models, project milestones and data sources. |

Use **Export CSV** to download the current comparison, annual scenario or a research table. The planner uses all 20 weeks. The backtests use only earlier observations to set departure rules.

## Where the evidence holds

The study covers **August 3–December 20, 2026**. Each New York minute from 06:00 through 21:59 contributes one simulated start per station pair, totaling 3,225,600 starts across 12 pairs in each direction. The grid weights minutes equally. Formal deadline tests cover Columbia ↔ Times Sq only.

- **Timing.** Across [six retrospective windows](WALKFORWARD.md), weekday trips fit the hourly P95 forecast in 95.06% of resolved starts on the 1 and 94.79% via 96 St. These windows overlap the original study dates.
- **Alternatives.** In the weekday 08:00 hour, changing at 72 St added 0.28 minutes on average versus staying aboard. The 17:00 return via 96 St had a median saving of zero and only 84.7% paired coverage. See [route comparisons](EXTENSIONS.md) and [the three-way table](reports/same_train.csv).
- **Gaps.** Of 134,400 Columbia → Times Sq starts, 110,338 had both direct and 96 St outcomes. Pairing fell from 96.4% on weekdays to 46.5% on weekends. Advice requires at least 90% resolved starts and 20 observed dates for the relevant route and hour. [MTA notices](SERVICE.md) provide context for [daily gaps](reports/calendar.csv). Their causes remain unknown.

[Subway Data NYC](https://subwaydata.nyc/how-it-works) reconstructs stop events from final feed predictions. Platform identifiers and coordinates come from [MTA GTFS](https://rrgtfsfeeds.s3.amazonaws.com/gtfs_subway.zip). Actual door times, crowding and rider behavior are unobserved. This independent historical study provides no live service updates or guaranteed arrival times.

## Reproduce the release

On macOS or Linux, run `bash reproduce.sh` in the project root. The script locates Python 3.12, creates a local virtual environment, installs the lock file and runs the offline study and tests. The first install requires internet access.

To use Make instead, run

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
make run
```

After installation, `make run` works offline with the packaged replays, profiles and audit tables. Without Make, run the same steps in the activated environment.

```bash
python -m src.analyze
python -m src.walkforward
python -m src.calendar_audit
python -m src.extensions_eval
python -m src.publish
python -m unittest discover -s tests -v
```

**Full rebuild.** Run `make full` to retrieve the [daily archives](https://subwaydata.nyc/programmatic-access) (about 179 MB). The [Makefile](Makefile) runs `fetch`, `prepare --force`, `profiles`, `walkforward`, `archive_check`, `alternatives` and `return_trip` before `make run`. A SHA-256 mismatch stops the rebuild. See the [archive guide](ARCHIVE.md) for details. The curated [service evidence](data/service_evidence.csv) remains fixed. Raw downloads, caches and environments stay outside the release.

**Optional browser checks.** With Node.js 22, npm and Google Chrome installed, run

```bash
npm install --no-save --package-lock=false playwright@1.62.1
node tests/browser.cjs
```

**Edit the page.** Change [the templates](templates/) and run `python -m src.publish` to regenerate the standalone HTML. [Methods](METHODS.md) maps the source files to their outputs, including the [downtown](reports/south_routes.csv) and [uptown](reports/north_routes.csv) tables, [model scores](reports/model_scores.csv) and [walk-forward policies](reports/walk_policy.csv).

See the [release checklist](VERIFICATION.md) for test coverage and the [workflow runs](https://github.com/yuyuhsiao0975/nyc-subway-reliability/actions/workflows/verify.yml) for current results.

## GitHub Pages

[Open Subway Lab](https://yuyuhsiao0975.github.io/nyc-subway-reliability/) or go directly to [Backtests](https://yuyuhsiao0975.github.io/nyc-subway-reliability/#evidence), [Annual commute](https://yuyuhsiao0975.github.io/nyc-subway-reliability/#commute) or the [Study plan](https://yuyuhsiao0975.github.io/nyc-subway-reliability/#study). Pages serves `docs/` on `main`. After editing a template, run `python -m src.publish` and commit the rebuilt `docs/index.html` with the source changes. Keep `docs/.nojekyll` in place.
