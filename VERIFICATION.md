# Release verification

This release was checked locally on macOS with Python 3.12.16 in an isolated virtual environment. [The dependency lock](requirements.lock) records the installed versions. The original repository was supplied as an archive without Git history. Its Explorer and the separate HTML were identical.

## Acceptance results

| Check | Result |
| --- | --- |
| Original run | Nine original tests passed. Original CSV files and HTML reproduced byte for byte. OLS differences in the unrounded JSON were below 10⁻¹². |
| Original scorecards | Unchanged model, deadline and equal-start CSVs. The [audit trail](data/baseline_audit.csv) preserves the original six zero-filled wait maxima alongside the corrected [report](reports/archive_audit.csv). |
| Full raw rebuild | All 140 input SHA-256 digests, daily drop rates and paired counts matched. Each of 134,400 focal minutes agreed on seven wait and duration fields. The original compressed focal replay also matched byte for byte. |
| Directional replay | 1,612,800 platform minutes each way. Every original downtown duration matched the extended replay before the 72 St comparison. |
| Evidence | All 89 selected record identifiers matched the dated NY Open Data extracts. Alert dates and order ranges were checked directly. No missing trip was assigned a cause. |
| Python suite | 44 tests passed across seven files, including synthetic train choice, unknowns, fresh and stale endpoints, dates, thresholds, leakage, trip pairing, model splits, report order and embedding. |
| Browser suite | Chrome 159 with Playwright in offline mode at 1440, 1024, 768, 390 and 320 CSS pixels. All four views passed with no HTTP requests or JavaScript errors. |
| Planning cross-check | 9,360 combinations of stations, directions, day types, quantiles, strategies and goals agreed with an independent forward enumeration of feasible minutes in the browser. Both searches use the same packaged profiles. |

Browser tests cover both walk inputs, invalid time and walk limits, transfer seconds, an 08:21 hour boundary, weekend suppression, an available transfer when the direct estimate is withheld, keyboard station and calendar actions, four home-station deadlines, annual scenarios, CSV downloads and reset. The [test script](tests/browser.cjs) runs against the local file. The width checks used browser emulation.

## What is reproducible

Run `bash reproduce.sh` in the unpacked project on macOS or Linux. For an already activated environment with the locked packages, `make run` performs the offline rebuild. Use `make full` to download and rebuild the event-derived assets. The curated record links stay fixed across builds. Recheck [source coverage](SERVICE.md) if refreshing them.

- The published holdout was established by the original study. Retrospective checks reuse some of its dates.
- For the original source snapshot, the focal replay SHA-256 is `794a8fa65aad998655f4c1e31a1131d989eb91b4875001a4af037add89d55c21`. The original hourly JSON SHA-256 was `1a74e74e923027d43361cd4bfcb4ca0808e8acf37b502129a27b09d0589e78e0`. The updated JSON corrects contextual medians.
- The [release checksums](SHA256SUMS) cover the distributed files other than the checksum file itself. Rebuilding on another platform can change unrounded floating-point results or compression bytes.

## Deployment

[GitHub Actions](https://github.com/yuyuhsiao0975/nyc-subway-reliability/actions/workflows/verify.yml) rebuilds the analysis and runs Python and Chromium tests on pushes, pull requests and manual triggers. The [public dashboard](https://yuyuhsiao0975.github.io/nyc-subway-reliability/) is served from `docs/index.html` on `main`. Check the [Pages deployments](https://github.com/yuyuhsiao0975/nyc-subway-reliability/deployments/github-pages) for the published revision.
