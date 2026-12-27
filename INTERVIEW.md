# Can I spend the two minutes I save?

## Portfolio case

A rider at Columbia needs to reach the Times Sq platform by 09:00. On weekday mornings, changing at 96 St saved an average of **2.31 minutes** in 5,801 matched departures. When the rider used that advantage to start at 08:39, the transfer met the deadline on **18 of 20** test weekdays. Staying on the 1 from 08:37 worked on **20 of 20**. Starting both trips at 08:39 gave the same 18/20 result for each. Departure timing matters when interpreting that comparison.

The [dashboard](docs/index.html) lets readers vary the deadline, walking time and transfer margin. It also shows missing trips and withholds advice when the historical sample is too thin. The [methods](METHODS.md) explain how the replay preserves the first available train and separates matched starts from deadline tests.

## 60-second interview answer

“I wanted to know whether switching at 96th Street let me leave later for a nine o’clock interview. I used Python and SQL to replay 140 days of subway service. Every minute, I placed a rider on the Columbia platform. Both options started on the same 1 train. One rider stayed on, and the other took the first eligible 2 or 3.

“The transfer won almost nine times out of ten during the weekday eight o’clock hour. I then set departure times using the first sixteen weeks and checked the last four. The local made it twenty times out of twenty. Leaving two minutes later with the transfer worked eighteen times. When both started at 8:39, both made it eighteen times. For an important appointment, I’d keep those two minutes as a cushion.”

## Résumé bullet

- Built a Python and SQL subway simulator covering 3.23 million platform starts across 24 directional station pairs, compared quantile models over six chronological windows, and shipped an offline dashboard that flags incomplete route estimates.

## Evidence for follow-up questions

- [Same starts](reports/same_start_0900.csv) and [different departure rules](reports/deadline_backtest.csv) show why the 20/20 and 18/20 outcomes cannot isolate the effect of switching. One day changes either observed rate by five percentage points.
- [Date-level resampling](reports/day_bootstrap.csv) put the 95% interval for the morning mean saving at 2.15–2.46 minutes. This describes uncertainty about the mean across sampled weekdays.
- [Six retrospective checks](WALKFORWARD.md) found weekday P95 coverage of 95.06% on the 1 and 94.79% via 96 St. Only 46.5% of weekend starts had both outcomes over the full study. The [service review](SERVICE.md) keeps the cause of missing trips open.
