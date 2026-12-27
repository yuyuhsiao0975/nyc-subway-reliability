"""Render the self-contained explorer and README chart. No network requests."""

import csv
import json

from .profiles import REPORTS, ROOT


def chart(summary):
    groups = [
        r
        for r in summary["paired"]
        if r["segment"] in ("weekday_08", "weekday_other", "weekday_peak", "weekday")
    ]
    groups.sort(
        key=lambda r: ["weekday_08", "weekday_peak", "weekday_other", "weekday"].index(
            r["segment"]
        )
    )
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 325" font-family="Arial, Helvetica, sans-serif" fill="#181b1e" role="img"><title>Stay or transfer, paired weekday replay at Columbia</title><rect width="880" height="325" fill="#f6f4ef"/>',
        '<rect width="880" height="6" fill="#d72a20"/><text x="24" y="41" font-weight="bold" font-size="24">When does the 96 St transfer help?</text>',
        '<text x="24" y="66" font-size="15">Columbia → Times Sq   /   45 s connection   /   03 Aug – 20 Dec 2026</text>',
    ]
    for x, name in [
        (24, "PLATFORM START"),
        (231, "TRANSFER FASTER"),
        (520, "MEAN SAVED"),
        (667, "P95 • STAY / CHANGE"),
    ]:
        svg.append(
            f'<text x="{x}" y="110" font-size="12" font-weight="bold">{name}</text>'
        )
    for i, (label, g) in enumerate(
        zip(
            ["08:00–08:59", "Peak windows", "Off-peak windows", "All weekday hours"],
            groups,
        )
    ):
        y = 144 + i * 40
        svg.append(
            f'<text x="24" y="{y}" font-size="16">{label}</text><rect x="231" y="{y - 12}" width="190" height="12" fill="#dedad0"/><rect x="231" y="{y - 12}" width="{190 * g["transfer_win"]:.2f}" height="12" fill="#d72a20"/><text x="433" y="{y}" font-size="16">{g["transfer_win"]:.1%}</text><text x="520" y="{y}" font-size="16">{g["save_mean"]:.2f} min</text><text x="667" y="{y}" font-size="16">{g["stay_p95"]:.2f} / {g["change_p95"]:.2f} min</text>'
        )
    svg.append(
        '<text x="24" y="303" font-size="13">Peak = 07:00–09:59 and 16:00–18:59. Resolved pairs only. Data from Subway Data NYC and MTA.</text></svg>'
    )
    return "".join(svg)


def rows(name):
    with (REPORTS / (name + ".csv")).open() as stream:
        return list(csv.DictReader(stream))


def matched_table(records):
    keyed = {(r["platform"], r["strategy"]): r for r in records}
    if len(keyed) != len(records):
        raise ValueError("Duplicate equal-start result")

    def result(m, v):
        r = keyed.get((m, v))
        return (r["on_time"] + " / " + r["known"]) if r and int(r["known"]) else "—"

    return [
        [m, result(m, "local"), result(m, "via45")]
        for m in sorted(set(r["platform"] for r in records))
    ]


def main():
    doc = ROOT / "docs"
    doc.mkdir(exist_ok=True)

    def include(name):
        return (ROOT / "templates" / name).read_text().strip()

    summary = json.loads((REPORTS / "summary.json").read_text())
    assets = {"profiles": {}, "matched": matched_table(rows("same_start_0900"))}
    for direction in ("south", "north"):
        values = json.loads((ROOT / f"data/{direction}.json").read_text())
        if len(values) != 384:
            raise ValueError("Incomplete directional profiles")
        assets["profiles"].update(values)
    for table in (
        "calendar",
        "walk_scores",
        "walk_policy",
        "extension_deadlines",
        "station_wait_seconds",
        "archive_sensitivity",
        "model_scores",
        "paired_ols",
        "paired_comparison",
        "day_bootstrap",
        "observed_wait",
    ):
        assets[table] = rows(table)
    assets["calls"] = {}
    for r in rows("station_calls"):
        if r["stop_id"] in ("116S", "117S", "118S", "120S", "127S", "128S"):
            assets["calls"].setdefault(r["date"], {})[r["stop_id"] + r["route_id"]] = [
                int(r["daytime_usable"]),
                int(r["daytime_calls"]),
            ]
    html = include("explorer.html")
    for name in ("style.css", "skyline.svg", "study.html", "planner.js", "research.js"):
        html = html.replace("{{" + name + "}}", include(name))
    packed = json.dumps(
        assets, allow_nan=False, ensure_ascii=False, separators=(",", ":")
    )
    html = html.replace("__PAYLOAD__", packed.replace("<", "\\u003c"))
    (doc / "index.html").write_text(html + "\n")
    (REPORTS / "weekday.svg").write_text(chart(summary))
    print("Built standalone docs/index.html and reports/weekday.svg")


if __name__ == "__main__":
    main()
