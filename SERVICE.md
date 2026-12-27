# Service evidence for the West Side corridor

On five weekends, MTA work orders named all four study origins, including 116 St–Columbia University. Only **846 of 9,600** simulated Columbia → Times Sq starts on those dates had both outcomes in the original 45-second replay (8.8%). This is a retrospective overlap. The cause of each missing outcome remains unknown.

The [calendar evidence](data/service_evidence.csv) gives one representative official record for each of 89 dates, including 32 weekend days. Each link opens an individual general order or service alert on NY Open Data. The [daily replay audit](reports/archive_audit.csv) supplies the paired counts.

## Weekends with all four origins listed

Six orders cover five distinct weekends. Two orders overlap on September 19–20. The table counts each date once, using 960 attempted starts per day.

| Dates in 2026 | General orders | Saturday paired | Sunday paired |
| --- | --- | ---: | ---: |
| Sep 12–13 | [202615332](https://data.ny.gov/resource/umx2-k5hm.json?go_id=202615332) | 60 | 164 |
| Sep 19–20 | [202615397](https://data.ny.gov/resource/umx2-k5hm.json?go_id=202615397), [202615394](https://data.ny.gov/resource/umx2-k5hm.json?go_id=202615394) | 0 | 176 |
| Oct 3–4 | [202615640](https://data.ny.gov/resource/umx2-k5hm.json?go_id=202615640) | 0 | 271 |
| Oct 10–11 | [202615645](https://data.ny.gov/resource/umx2-k5hm.json?go_id=202615645) | 0 | 175 |
| Oct 31–Nov 1 | [202615842](https://data.ny.gov/resource/umx2-k5hm.json?go_id=202615842) | 0 | 0 |

Five of the eight dates with zero paired starts appear in this table. The other three require particular care.

- **Nov 7** — The MTA reported delays on the 1/2/3 after [signal work near 96 St](https://data.ny.gov/resource/7kct-peq7.json?alert_id=563977). The record documents one afternoon update.
- **Nov 8** — A [door issue at 79 St](https://data.ny.gov/resource/7kct-peq7.json?alert_id=564162) delayed downtown 1 service at 13:01. A [13:02 update](https://data.ny.gov/resource/7kct-peq7.json?alert_id=564163) said the issue had been corrected.
- **Nov 14** — An [order affecting 79 St and 86 St](https://data.ny.gov/resource/umx2-k5hm.json?go_id=202615936) covered the weekend. Separately, the [11:28 alert](https://data.ny.gov/resource/7kct-peq7.json?alert_id=566021) reported downtown 1 trains bypassing the study origins between 145 St and 96 St. The [11:33 update](https://data.ny.gov/resource/7kct-peq7.json?alert_id=566024) reported a return to scheduled stops on that stretch.

None of these observations establishes a full day of skipped service.

## Search scope and interpretation

The review targeted August 3–December 20, 2026, with priority given to weekend gaps. Searches for dated MTA weekend notices were supplemented by two MTA datasets hosted by New York State.

- [MTA Subway General Orders](https://data.ny.gov/Transportation/MTA-Subway-General-Orders-Beginning-2019/umx2-k5hm) describe planned work and potentially affected services. The extract contained 725 orders, 132 of which listed the 1, 2 or 3. The latest start date was November 29. We screened station lists and work descriptions for the West Side corridor. We retained Saturday and Sunday dates within relevant weekend work windows. Where a work description named 125 St but the affected station list was empty, the note identifies the omission. No platform direction or specific hours of suspended service were inferred from an order.
- [MTA Service Alerts](https://data.ny.gov/Transportation/MTA-Service-Alerts-Beginning-April-2020/7kct-peq7/about_data) record individual updates. The extract contained 3,122 NYCT Subway updates for the 1, 2 or 3 from July 1 through November 29 at 17:54. Of these, 1,841 fell in the study's date window and 06:00–21:59 clock range as published. We checked headers and descriptions for corridor stations, southbound or both-direction changes, and diversions that bypass the corridor. An alert time indicates when the update was issued. Incident start times and durations can differ.

The CSV retains 22 weekend dates linked to 11 representative orders, plus 67 dates linked to individual alerts. Orders take priority on those weekends. The list is selective. Multiple notices can apply to one day and updates can supersede earlier information. Zero matches provide no evidence of normal operation. The available extracts do not establish December conditions. All six December weekend dates in the study remain unannotated.

The records provide context for auditing the replay. They do not enter train selection, model inputs, threshold selection, estimates or missing-value imputation. Original archive gaps, filtering, service changes and other disruptions can coexist.

## Snapshot identifiers

The following SHA-256 values identify the reviewed extracts. The repository distributes only the selected dates, concise summaries and record links. Future exports can change as the MTA revises the datasets.

| Extract | SHA-256 |
| --- | --- |
| General orders | `e9bd2670dca366434483c2ab5447ce7e867d41ba172b6c8e33f69c69b2b6a133` |
| Service alerts | `4420c1d50b59a4c35f558e41ed98ebbb271191b67c45be7f3029a0f3fdc4ef42` |
