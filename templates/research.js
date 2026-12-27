const pages = ["planner", "evidence", "commute", "study"];
function page() {
  const current = pages.includes(location.hash.slice(1))
    ? location.hash.slice(1)
    : pages[0];
  for (const p of pages) {
    $(p).hidden = p !== current;
    let link = document.querySelector('nav a[href="#' + p + '"]');
    if (p === current) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", () => {
  page();
  $("main").focus({ preventScroll: true });
});
$("top").onclick = () => {
  scrollTo(0, 0);
  document.querySelector(".brand").focus();
};
function sameStart() {
  const all = $("allStarts").getAttribute("aria-expanded") === "true";
  txt("allStarts", all ? "Key starts" : "All minutes");
  html(
    "matched",
    table(
      ["Platform by", "Stay on 1", "Via 96 St"],
      DB.matched.filter(
        (r) => all || ["08:35", "08:37", "08:39"].includes(r[0]),
      ),
      "Same departure test",
    ),
  );
}
$("allStarts").onclick = () => {
  $("allStarts").setAttribute(
    "aria-expanded",
    $("allStarts").getAttribute("aria-expanded") !== "true",
  );
  sameStart();
};
const bounds = (r) =>
  r.lower === "" ? "—" : pc(r.lower) + " – " + pc(r.upper);
function deadlines() {
  const single = val("goalSet") === "single";
  const data = DB.extension_deadlines.filter(
    (r) => r.gate === "raw" && single === (r.deadline !== "quarter_hours"),
  );
  html(
    "deadlines",
    table(
      [
        "Route",
        single ? "Start" : "Mean budget",
        "On time / known",
        "Unknown",
        "Observed",
        "Bounds",
      ],
      data.map((r) => [
        (r.direction === "uptown" ? "↑ " : "↓ ") + routeName(r.strategy),
        single ? r.platform_time : fmt(r.mean_planned_min, 2) + " min",
        cnt(r.on_time) + " / " + cnt(r.resolved),
        r.unknown,
        pc(r.coverage),
        bounds(r),
      ]),
      "Deadline outcomes",
    ),
  );
}
$("goalSet").oninput = deadlines;
const sum = (arr, k) => arr.reduce((s, r) => s + Number(r[k]), 0);
const legs = ["local", "via45"];
function calibration() {
  const select = (r) => r.segment === val("segment") && +r.q === num("target");
  const data = DB.walk_scores.filter(
    (r) => select(r) && r.method === val("model"),
  );
  const policy = DB.walk_policy.filter(
    (r) => select(r) && r.gate === val("gate"),
  );
  const by = (arr, v) =>
    arr.filter((r) => r.strategy === v).sort((a, b) => a.fold - b.fold);
  const series = legs.map((v, i) => [
    routeName(v),
    by(data, v).map((r) => (missing(r.coverage) ? null : r.coverage * 100)),
    i ? red : black,
  ]);
  const label = (r) =>
    r.test_start.slice(5).replace("-", "/") +
    "–" +
    r.test_end.slice(5).replace("-", "/");
  html(
    "calChart",
    lineChart(
      by(data, "local").map((r) => r.test_start.slice(5).replace("-", "/")),
      series,
      "Forecast coverage by test window",
      "%",
      100 * num("target"),
    ),
  );
  html(
    "calCaption",
    '<p class="small">Window start dates · ' +
      legs
        .map((v) => {
          const d = by(data, v),
            n = sum(d, "resolved"),
            a = sum(d, "attempts");
          return (
            routeName(v) +
            " covered " +
            pc(sum(d, "on_time") / n, 2) +
            " of " +
            cnt(n) +
            " resolved starts (" +
            pc(n / a) +
            " complete)."
          );
        })
        .join(" ") +
      " A missing point has no resolved outcomes.</p>",
  );
  html(
    "calData",
    table(
      [
        "Test window",
        "Route",
        "Known / issued",
        "Dates",
        "Coverage",
        "Gap · pp",
        "Min planned",
        "Pinball · min",
        "P50 MAE · min",
        "Bounds",
      ],
      data.map((r) => [
        label(r),
        routeName(r.strategy),
        cnt(r.resolved) + " / " + cnt(r.issued),
        r.eligible_dates,
        pc(r.coverage),
        signed(r.gap_pp),
        fmt(r.mean_planned_min, 2),
        fmt(r.pinball_min, 3),
        fmt(r.median_mae_min, 3),
        bounds(r),
      ]),
      "Quantile calibration",
    ) +
      '<p class="small">Gap is observed coverage minus target in percentage points. Pinball loss penalizes underestimates more strongly at high percentiles. P50 MAE measures the mean absolute error of the median prediction. Bounds include every issued forecast.</p>',
  );
  const cols = [
    "Route",
    "Requested",
    "Withheld",
    "Issued",
    "Unknown",
    "On time / known",
    "Observed",
    "Bounds",
    "Avg min",
  ];
  function gateRow(d) {
    const [n, w, i, u, z, k] = [
      "attempts",
      "abstained",
      "issued",
      "unknown",
      "on_time",
      "resolved",
    ].map((key) => sum(d, key));
    return [
      routeName(d[0].strategy),
      cnt(n),
      cnt(w),
      cnt(i),
      cnt(u),
      cnt(z) + " / " + cnt(k),
      pc(z / k),
      i ? pc(z / i) + " – " + pc((z + u) / i) : "—",
      fmt(d.reduce((s, r) => s + r.mean_planned_min * r.issued, 0) / i, 2),
    ];
  }
  html(
    "gateData",
    table(
      cols,
      legs.map((v) => gateRow(by(policy, v))),
      "Withheld plans and unknown outcomes",
    ) +
      '<p class="small">' +
      (sum(policy, "issued") === 0
        ? "No eligible plans. All requests were withheld. "
        : "") +
      "Bounds apply to issued plans only. Unknown means a plan was issued but its outcome could not be reconstructed.</p>",
  );
  html(
    "foldData",
    table(
      ["Test window", ...cols],
      policy.map((r) => [label(r), ...gateRow([r])]),
      "Policy results by fold",
    ),
  );
}
["gate", "target", "model", "segment"].forEach(
  (id) => ($(id).oninput = calibration),
);
function calendar() {
  const dateTitle = (r) =>
    new Date(r.date + "T12:00:00Z").toLocaleDateString("en-US", {
      timeZone: "UTC",
      month: "long",
      weekday: "long",
      day: "numeric",
    });
  const c = DB.calendar;
  html(
    "calendar",
    [8, 9, 10, 11, 12]
      .map((m, i) => {
        let days = c.filter((r) => +r.date.slice(5, 7) === m);
        return `<div class="month"><strong>${["August", "September", "October", "November", "December"][i]}</strong>${[..."MTWTFSS"].map((d) => "<span>" + d + "</span>").join("")}${days
          .map((r, j) => {
            const rate = +r.paired_rate,
              title = dateTitle(r) + ", " + r.paired + " of 960 paired";
            return `<button type="button" title="${title}" aria-label="${title}" data-date="${r.date}" class="c${rate === 0 ? 0 : rate < 0.5 ? 1 : rate < 0.9 ? 2 : 3}" style="${j === 0 ? "grid-column:" + ((c.indexOf(r) % 7) + 1) : ""}">${+r.date.slice(-2)}</button>`;
          })
          .join("")}</div>`;
      })
      .join(""),
  );
  const buttons = [...$("calendar").querySelectorAll("button")];
  const monthChoice = $("monthChoice");
  function monthDisplay() {
    document
      .querySelectorAll(".month")
      .forEach(
        (m, i) =>
          (m.hidden = compact.matches && i !== monthChoice.selectedIndex),
      );
  }
  compact.addEventListener("change", monthDisplay);
  monthChoice.oninput = () =>
    show(
      c.findIndex((r) => +r.date.slice(5, 7) === monthChoice.selectedIndex + 8),
    );
  function show(idx) {
    monthChoice.selectedIndex = +c[idx].date.slice(5, 7) - 8;
    monthDisplay();
    const row = c[idx];
    buttons.forEach((b, i) => {
      b.tabIndex = i === idx ? 0 : -1;
      b.setAttribute("aria-pressed", i === idx);
    });
    const calls = DB.calls[row.date];
    const callRows = [116, 117, 118, 120, 127, 128].map((n) => [
      station(n),
      ...[1, 2, 3].map((l) => calls[n + "S" + l].join(" / ")),
    ]);
    const reason = row.note
      ? esc(row.note) +
        ' <a target="_blank" rel="noopener" href="' +
        esc(row.source_url) +
        '">MTA record ↗</a>'
      : "No matched notice in the reviewed records.";
    html(
      "dateInfo",
      `<div class="between"><h3>${dateTitle(row)}</h3><strong>${row.paired} / 960 paired · ${pc(row.paired_rate)}</strong></div>
      <p>${reason}</p><p class="small">${row.cause === "unknown" ? "The cause of each gap remains unknown. " : ""}The official extracts end November 29. Use arrow keys to move by day or week.</p>
      ${table(["Unresolved", "No first train", "No 96 St arrival", "No connection", "Both ends missing", "Local only missing", "Transfer only missing"], [[row.unresolved, row.no_board, row.no_96_arrival, row.no_connection, row.both_finals_missing, row.local_missing, row.transfer_missing]], "Missing stages")}
      <details><summary>Neighboring stations · usable / recorded calls</summary>${table(["Downtown · 06:00–21:59", "1", "2", "3"], callRows, "Station evidence")}<p class="small">A station can have no scheduled calls for a route. A missing or rejected observation alone cannot establish a service suspension.</p></details>`,
    );
  }
  buttons.forEach((b, i) => {
    b.onclick = () => show(i);
    b.onkeydown = (e) => {
      const d = { ArrowRight: 1, ArrowLeft: -1, ArrowUp: -7, ArrowDown: 7 }[
        e.key
      ];
      if (!d) return;
      e.preventDefault();
      const j = Math.max(0, Math.min(i + d, c.length - 1));
      show(j);
      buttons[j].focus();
    };
  });
  show(c.findIndex((r) => r.date === "2026-10-31"));
  html(
    "fresh",
    table(
      ["Segment", "Filter", "Pairs", "Complete", "Min saved", "Transfer wins"],
      DB.archive_sensitivity.map((r) => [
        r.segment.replace("weekday_08", "Weekday 08h"),
        r.screen,
        cnt(r.paired),
        pc(r.paired_rate, 2),
        signed(r.mean_saved_min),
        pc(r.win_rate),
      ]),
      "Filter sensitivity",
    ),
  );
}
function waitHeat() {
  const data = DB.station_wait_seconds.filter(
      (r) => r.weekend === val("waitDay"),
    ),
    k = val("waitMetric");
  const measure = (r) =>
    k === "missing" ? 100 * (1 - r.count / r.size) : +r[k];
  const high = Math.max(1, ...data.map(measure));
  html(
    "waitMap",
    table(
      ["Hour", ...homes.map(station)],
      HOURS.map((h) => [
        pad(h) + ":00",
        ...homes.map((n) => {
          const row = data.find((r) => r.origin === n + "S" && +r.hour === h),
            v = measure(row);
          return k !== "missing" && !row[k]
            ? "—"
            : `<span style="display:block;background:rgba(218,91,53,${0.05 + (0.47 * v) / high});padding:3px 7px">${fmt(v, k === "missing" ? 1 : 0)}${k === "missing" ? "%" : ""}</span>`;
        }),
      ]),
      "Initial platform wait by station",
    ),
  );
}
$("waitMetric").oninput = $("waitDay").oninput = waitHeat;
sameStart();
deadlines();
calibration();
calendar();
waitHeat();
selection("home", homes, 117, optionLabel);
selection("work", offices, 127, optionLabel);
selection("outHour", HOURS, 8, hourStr);
selection("backHour", HOURS, 19, hourStr);
let homeRows = [];
function compareHomes() {
  homeRows = [];
  const b = num("work"),
    s = num("annualCross"),
    workExit = num("outExit");
  const inputs = [
    "outIn",
    "outExit",
    "workGoal",
    "extra116",
    "extra117",
    "extra118",
    "extra119",
  ];
  const enabled = val("legs") !== "back";
  $("homePanel").hidden = !enabled;
  if (!enabled) return;
  if (inputs.some((id) => !$(id).checkValidity() || val(id) === "")) {
    txt(
      "homeComparison",
      "Use a work deadline of 08:00 to 21:59 and whole minutes for each walk.",
    );
    return;
  }
  const deadline = $("workGoal").valueAsNumber / 60000 - workExit;
  const options = ["local", "via" + s, ...(b === 123 ? [] : ["alt" + s])];
  const rows = homes.map((a) => {
    const entry = num("extra" + a);
    const cells = options.map((k) => {
      const p = plan(deadline, k, 2, (h) => getGroup(a, b, 0, h, false));
      homeRows.push({
        home: station(a),
        work: station(b),
        arrive_by: val("workGoal"),
        strategy: routeName(k),
        entry_min: entry,
        exit_min: workExit,
        connection_s: s,
        door_time: p?.ok ? clock(p.m - entry) : "",
        platform_time: p?.ok ? clock(p.m) : "",
        resolved: p?.v.n ?? 0,
        total: p?.g.total ?? "",
        dates: p?.v.d ?? 0,
        available: !!p?.ok,
      });
      return p?.ok ? clock(p.m - entry) : "Withheld";
    });
    return [
      station(a) + (num("home") === a ? " · selected" : ""),
      entry + " min",
      ...cells,
    ];
  });
  txt(
    "homeCaption",
    "Weekday P95 door times to " +
      station(b) +
      ". Each option uses its own departure hour and the same " +
      workExit +
      " min exit allowance. These results use all 20 weeks and do not change the annual calculation.",
  );
  html(
    "homeComparison",
    table(
      ["Home station", "Walk in", ...options.map(routeName)],
      rows,
      "Door times for a shared work deadline",
    ),
  );
}
$("homePanel").oninput = compareHomes;
$("equalWalk").onclick = () => {
  if (!$("outIn").checkValidity()) return;
  for (const a of homes) $("extra" + a).value = val("outIn");
  compareHomes();
};

function annual() {
  annualRows = [];
  const a = num("home"),
    b = num("work"),
    days = num("days"),
    cross = num("annualCross");
  if (b === 123) $("outSwitch").value = "via";
  $("outSwitch").disabled = b === 123;
  const paths = ["out", "back"].filter((p) => {
    const enabled = val("legs") === "both" || val("legs") === p;
    $(p).hidden = !enabled;
    $(p + "In").disabled = $(p + "Exit").disabled = !enabled;
    return enabled;
  });
  compareHomes();
  if (!$("annual").checkValidity()) {
    txt(
      "annualResult",
      "Enter 1–366 whole commute days and 0–90 minutes for each walk.",
    );
    txt("annualTable", "No calculation for invalid inputs.");
    return;
  }
  const rows = paths.map((p) => {
    const up = p === "back",
      h = num(p + "Hour"),
      g = getGroup(up ? b : a, up ? a : b, 0, h, up);
    const key = (up ? "via" : val("outSwitch")) + cross;
    const v = g[key],
      ok = paired(g, v),
      count = v?.pair?.[0] || 0,
      walk = num(p + "In") + num(p + "Exit");
    const baseline = ok ? ((v.base / 60 + walk) * days) / 60 : null,
      transfer = ok ? ((v.ride / 60 + walk) * days) / 60 : null;
    const line = up ? "Uptown" : "Downtown";
    annualRows.push({
      direction: line,
      home: station(a),
      work: station(b),
      days,
      hour: h,
      transfer: routeName(key),
      minimum_s: cross,
      entry_min: num(p + "In"),
      exit_min: num(p + "Exit"),
      matched: count,
      attempts: g.total,
      dates: v?.pdays || 0,
      eligible: ok,
      local_hours: baseline,
      transfer_hours: transfer,
      saved_hours: ok ? baseline - transfer : null,
    });
    return [
      line + " · " + routeName(key),
      pad(h) + ":00",
      cnt(count) + " / " + cnt(g.total),
      pc(count / g.total),
      v?.pdays || 0,
      walk + " min",
      fmt(baseline, 2),
      fmt(transfer, 2),
      ok ? signed(baseline - transfer) : "Withheld",
    ];
  });
  if (annualRows.some((x) => !x.eligible)) {
    html(
      "annualResult",
      "<h2>Insufficient paired coverage</h2><p>" +
        annualRows
          .filter((r) => !r.eligible)
          .map(
            (r) =>
              r.direction +
              " at " +
              pad(r.hour) +
              ":00 has " +
              pc(r.matched / r.attempts) +
              " paired starts across " +
              r.dates +
              " dates.",
          )
          .join(" ") +
        " The total is withheld. Try a different hour or a single direction.</p>",
    );
  } else {
    const local = sum(annualRows, "local_hours"),
      transfer = sum(annualRows, "transfer_hours"),
      delta = local - transfer;
    html(
      "annualResult",
      `<div class="kicker">${days} commute days · ${paths.length * days} one-way trips</div>
      <h2 class="large"><span class="winner">${fmt(Math.abs(delta))} hours</span> ${delta >= 0 ? "saved" : "added"} by switching</h2><div class="numbers">${stat(fmt(local, 2) + " h", "Local incl. walks")}${stat(fmt(transfer, 2) + " h", "Transfer incl. walks")}${stat(fmt((Math.abs(delta) * 60) / days, 2) + " min", "Difference per day")}</div><p>${val("legs") === "back" ? station(b) : station(a)} ${val("legs") === "both" ? "↔" : "→"} ${val("legs") === "back" ? station(a) : station(b)}. Fixed walking times change the total hours equally for both plans.</p>`,
    );
  }
  html(
    "annualTable",
    table(
      [
        "Direction",
        "Hour",
        "Matched",
        "Complete",
        "Dates",
        "Walks",
        "Local h",
        "Switch h",
        "Saved h",
      ],
      rows,
      "Annual paired commute scenario",
    ),
  );
}
$("annual").oninput = annual;
$("annual").onsubmit = (e) => e.preventDefault();
$("importTrip").onclick = () => {
  $("home").value = val(north ? "to" : "from");
  $("work").value = val(north ? "from" : "to");
  $("annualCross").value = val("cross");
  $("outSwitch").value = val("change") === "72" ? "alt" : "via";
  if (tripForm.checkValidity()) {
    $("outIn").value = $("backExit").value = val(north ? "exit" : "entry");
    $("outExit").value = $("backIn").value = val(north ? "entry" : "exit");
  }
  annual();
};
annual();
function download(name, rows) {
  if (!rows.length) return;
  const columns = Object.keys(rows[0]),
    cell = (v) => '"' + String(v ?? "").replaceAll('"', '""') + '"';
  const content = [columns, ...rows.map((r) => columns.map((c) => r[c]))]
    .map((row) => row.map(cell).join(","))
    .join("\r\n");
  const a = document.createElement("a");
  a.download = "subway_" + name + ".csv";
  a.href = URL.createObjectURL(
    new Blob(["\ufeff", content], { type: "text/csv;charset=utf-8;" }),
  );
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
$("export").onclick = () => {
  const items = [
    ["planner", "Trip planner · current comparison", tripRows],
    ["annual", "Annual commute · current inputs", annualRows],
    ...(homeRows.length
      ? [["stations", "Home stations · same deadline", homeRows]]
      : []),
    ["walk_scores", "Calibration by window"],
    ["walk_policy", "Deadline policies and withheld plans"],
    ["calendar", "Daily gaps and source links"],
    ["extension_deadlines", "Route backtests"],
    ["station_wait_seconds", "Station waits"],
    ["model_scores", "Original model comparison"],
    ["archive_sensitivity", "Filter sensitivity"],
    ["paired_comparison", "Paired travel times"],
  ];
  $("files").replaceChildren();
  for (const [id, label, data = DB[id]] of items) {
    const b = document.createElement("button");
    b.textContent = label + (data.length ? "" : " · invalid inputs");
    b.disabled = !data.length;
    b.onclick = () => {
      download(id, data);
      $("downloads").close();
    };
    $("files").append(b);
  }
  $("downloads").showModal();
};
$("close").onclick = () => $("downloads").close();
page();
$("example").onclick = () => {
  $("reset").click();
  $("entry").value = 6;
  $("exit").value = 9;
  $("showMore").click();
  render();
};
html(
  "ols",
  table(
    ["Term", "Minutes", "Cluster SE", "95% interval"],
    DB.paired_ols.map((r) => [
      r.term.replaceAll("_", " "),
      signed(r.estimate_min),
      fmt(r.cluster_se, 3),
      signed(r.lo95) + " to " + signed(r.hi95),
    ]),
    "Regression coefficients",
  ),
);
const scores = DB.model_scores.filter(
  (r) => r.phase === "test" && r.segment === "all",
);
html(
  "models",
  table(
    ["Route", "Method", "P50 MAE · min", "P95 coverage", "P95 loss · min"],
    scores
      .filter((r) => +r.q === 0.95)
      .map((r) => [
        routeName(r.strategy),
        r.method === "hour_table" ? "Hourly" : "Boosting",
        fmt(
          scores.find(
            (t) =>
              t.strategy === r.strategy &&
              t.method === r.method &&
              +t.q === 0.5,
          ).mae_min,
          3,
        ),
        pc(r.hit, 2),
        fmt(r.pinball_min, 3),
      ]),
    "Holdout scores",
  ),
);
