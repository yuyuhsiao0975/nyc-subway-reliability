"use strict";
const $ = (id) => document.getElementById(id),
  val = (id) => $(id).value,
  num = (id) => +val(id);
const DB = JSON.parse($("data").textContent);
const pad = (n) => String(n).padStart(2, "0"),
  clock = (n) => pad(Math.floor(n / 60)) + ":" + pad(n % 60);
const cnt = (n) => Number(n).toLocaleString("en-US"),
  missing = (n) => n == null || n === "" || !Number.isFinite(+n);
const pc = (n, d = 1) => (missing(n) ? "—" : (100 * n).toFixed(d) + "%");
const fmt = (n, d = 1) => (missing(n) ? "—" : Number(n).toFixed(d));
const minutes = (s) => (missing(s) ? "—" : fmt(s / 60));
const signed = (n, d = 2) =>
  missing(n) ? "—" : (n > 0 ? "+" : "") + fmt(n, d);
const esc = (x) =>
  String(x)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const html = (id, s) => ($(id).innerHTML = s),
  txt = (id, s) => ($(id).textContent = s);
const dot = (s) =>
  '<span class="dots">' +
  [...s].map((x) => "<i>" + x + "</i>").join("") +
  "</span>";
const stat = (v, d) =>
  `<div class="stat"><strong>${v}</strong><span>${d}</span></div>`;
const red = "#d33126",
  black = "#20262b",
  HOURS = Array.from({ length: 16 }, (_, i) => i + 6);
const labels = [
  "125 St",
  "116 St – Columbia",
  "110 St – Cathedral Pkwy",
  "103 St",
  "96 St",
  "86 St",
  "79 St",
  "72 St",
  "66 St – Lincoln Center",
  "59 St – Columbus Circle",
  "50 St",
  "Times Sq – 42 St",
  "34 St – Penn Station",
];
const homes = [116, 117, 118, 119],
  offices = [123, 127, 128],
  station = (n) => labels[n - 116];
const selection = (id, arr, n, label = station) => {
  html(
    id,
    arr.map((v) => `<option value="${v}">${label(v)}</option>`).join(""),
  );
  $(id).value = n;
};
const routeName = (v) =>
  v === "local"
    ? "Stay on 1"
    : "Via " + (v.startsWith("alt") ? 72 : 96) + " St";
const hourStr = (h) => pad(h) + ":00–" + pad(h) + ":59";
const pass = (n, total, dates) =>
  total > 0 && n * 10 >= 9 * total && dates >= 20;
const good = (g, x) => !!x && pass(x.n, g.total, x.d);
const paired = (g, x) => !!x?.pair && pass(x.pair[0], g.total, x.pdays);
const getGroup = (a, b, w, h, north = false) =>
  DB.profiles[
    [a + (north ? "N" : "S"), b + (north ? "N" : "S"), w, h].join("-")
  ];
function table(head, rows, label = "Study data") {
  return `<div class="scroll" tabindex="0" role="region" aria-label="${esc(label)}"><table aria-label="${esc(label)}"><thead><tr>${head.map((x) => "<th scope='col'>" + x + "</th>").join("")}</tr></thead><tbody>${rows
    .map(
      (r) =>
        `<tr><th scope="row">${r[0]}</th>${r
          .slice(1)
          .map((x) => "<td>" + x + "</td>")
          .join("")}</tr>`,
    )
    .join("")}</tbody></table></div>`;
}
function lineChart(labels, series, title, unit, target = null, anchor = -1) {
  const W = 590,
    H = 232,
    left = 51,
    right = W - 22,
    top = 21,
    bot = H - 32;
  const values = series.flatMap((s) => s[1]).filter((n) => !missing(n));
  if (!values.length)
    return '<p class="warn">No resolved observations in these groups.</p>';
  const low = Math.max(
    0,
    Math.floor((Math.min(...values, target ?? Infinity) - 1) / 5) * 5,
  );
  const high = Math.min(
    unit === "%" ? 100 : Infinity,
    Math.ceil((Math.max(...values, target ?? 0) + 1) / 5) * 5,
  );
  const step = (high - low) / 4;
  const X = (i) => left + (i * (right - left)) / (labels.length - 1),
    Y = (v) => top + ((high - v) * (bot - top)) / (high - low);
  let body = "";
  for (let i = 0; i <= 4; i++) {
    let v = low + i * step;
    body += `<line x1="${left}" x2="${right}" y1="${Y(v)}" y2="${Y(v)}" stroke="#dedfdc"/><text x="${left - 8}" y="${Y(v) + 4}" text-anchor="end">${+v.toFixed(1)}${unit}</text>`;
  }
  if (anchor >= 0)
    body += `<rect x="${X(anchor) - 12}" y="${top}" width="24" height="${bot - top}" fill="#ffda69" opacity=".35"/>`;
  if (target != null)
    body += `<line x1="${left}" y1="${Y(target)}" x2="${right}" y2="${Y(target)}" stroke="#1f6071" stroke-dasharray="5,4" stroke-width="1.8"/>`;
  labels.forEach(
    (s, i) =>
      (body += `<text x="${X(i)}" y="${H - 9}" text-anchor="middle">${s}</text>`),
  );
  for (const [name, pts, color] of series) {
    pts.forEach((v, i) => {
      if (missing(v)) return;
      if (i && !missing(pts[i - 1]))
        body += `<line x1="${X(i - 1)}" y1="${Y(pts[i - 1])}" x2="${X(i)}" y2="${Y(v)}" stroke="${color}" stroke-width="2.6"/>`;
      body += `<circle cx="${X(i)}" cy="${Y(v)}" r="4" fill="white" stroke="${color}" stroke-width="2"><title>${name} · ${labels[i]} · ${fmt(v)}${unit}</title></circle>`;
    });
  }
  return `<div class="legends">${series.map(([name, _, c]) => `<span><i style="background:${c}"></i>${name}</span>`).join("")}${target == null ? "" : "<span>– – Target " + target + "%</span>"}</div><svg class="chart" preserveAspectRatio="xMidYMid meet" role="img" aria-label="${title}. Values are in the table below." viewBox="0 0 590 232" font-size="13" fill="#596163">${body}</svg>`;
}
let north = false,
  tripRows = [],
  annualRows = [],
  state = null;
const tripForm = $("trip");
const compact = window.matchMedia("(max-width: 620px)");
const optionLabel = (n) =>
  compact.matches
    ? { 117: "Columbia", 118: "110 St", 127: "Times Sq", 128: "Penn Stn" }[n] ||
      station(n)
    : station(n);
compact.addEventListener("change", () => {
  for (const id of ["from", "to", "home", "work"])
    for (const option of $(id).options)
      option.text = optionLabel(+option.value);
});
function setOD(a, b) {
  north = a > b;
  selection("from", north ? offices : homes, a, optionLabel);
  selection("to", north ? homes : offices, b, optionLabel);
}
function reverse() {
  setOD(num("to"), num("from"));
  render();
}
function plan(limit, key, idx, group) {
  for (let budget = 1; budget <= 90; budget++) {
    const m = limit - budget,
      h = Math.floor(m / 60),
      g = group(h),
      v = g?.[key];
    if (v && v.q[idx] <= budget * 60)
      return { m, h, budget, v, g, ok: good(g, v) };
  }
  return null;
}
function render() {
  tripRows = [];
  state = null;
  const a = num("from"),
    b = num("to"),
    day = $("day").selectedIndex,
    w = +(day >= 5),
    q = num("level");
  const canAlt = !north && b !== 123;
  if (!canAlt) $("change").value = "96";
  $("change").disabled = !canAlt;
  const change = num("change"),
    s = num("cross"),
    k = (change === 96 ? "via" : "alt") + s;
  const keys = ["local", k],
    inMin = num("entry"),
    outMin = num("exit");
  const names = keys.map(routeName),
    group = (h) => getGroup(a, b, w, h, north);
  const dayName = val("day"),
    level = ["P50", "P80", "P95"][q];
  txt(
    "headline",
    north
      ? "Take the 1 or start on the 2/3?"
      : `Stay on the 1 or switch at ${change} St?`,
  );
  txt(
    "settings",
    `${inMin} min in · ${outMin} min out · ${s} sec at ${change} St`,
  );
  txt("direction", north ? "Uptown ↑" : "Downtown ↓");
  drawMap(a, b, change);
  const valid = tripForm.checkValidity();
  $("error").hidden = valid;
  $("result").hidden = $("extras").hidden = !valid;
  if (!valid) {
    txt(
      "error",
      "Choose an arrival from 08:00 to 21:59. Use whole minutes for entry (0–45) and exit (0–30).",
    );
    return;
  }
  const limit = $("deadline").valueAsNumber / 60000 - outMin;
  const plans = keys.map((key) => plan(limit, key, q, group)),
    both = plans.every((p) => p?.ok);
  const desc = north
    ? ["Stay on 1", "Switch to 1 at 96 St"]
    : ["Stay on 1", "Switch at " + change + " St"];
  txt("timeLabel", inMin ? "Leave your door by" : "Be on the platform by");
  txt("mode", level + " · " + dayName);
  html(
    "times",
    plans
      .map((p, i) => {
        const winner = both && p.m > plans[1 - i].m;
        const when = p?.ok ? clock(p.m - inMin) : "—";
        const why = p?.ok
          ? `${p.budget} min incl. waits${inMin ? " · Platform " + clock(p.m) : ""}`
          : p
            ? "Low coverage · " + pc(p.v.n / p.g.total)
            : "No feasible start";
        return `<div><div class="route">${dot(i ? "23" : "1")} ${desc[i]}</div><div class="clock ${winner ? "winner" : ""}">${when}</div><small>${why}</small></div>`;
      })
      .join(""),
  );
  let note =
    "Departure advice needs at least 90% completeness and 20 dates per route. A dash means insufficient data or no feasible start.";
  if (both) {
    const gap = plans[1].m - plans[0].m;
    note = gap
      ? `${gap > 0 ? "Switching at " + change + " St" : "Staying on the 1"} lets you leave <strong>${Math.abs(gap)} min later</strong> at ${level}.`
      : "Both plans use the same whole-minute budget.";
    note += " Historical estimate only.";
  }
  html(
    "advice",
    '<svg aria-hidden="true" width="19" height="19" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="10" cy="10" r="8.2"/><path d="M10 5v5l3.5 2"/></svg><span>' +
      note +
      "</span>",
  );
  const qrows = [
    ["Start hour", (p) => pad(p.h) + ":00"],
    ...["Typical · P50", "P80", "P95"].map((n, j) => [
      n,
      (p) => minutes(p.v.q[j]),
    ]),
    ["Buffer vs. P50", (p) => minutes(p.v.q[q] - p.v.q[0])],
    [dayName + " median", (p) => minutes(p.v.mid[day])],
    ["Resolved", (p) => cnt(p.v.n) + " / " + cnt(p.g.total)],
    ["Dates", (p) => p.v.d],
    ["Complete", (p) => pc(p.v.n / p.g.total)],
  ];
  html(
    "quantiles",
    table(
      ["Minutes", ...names],
      qrows.map(([n, fn]) => [n, ...plans.map((p) => (p ? fn(p) : "—"))]),
      "Route percentiles",
    ),
  );
  txt(
    "qNote",
    `Each column uses its own platform hour. Percentiles pool ${w ? "weekends" : "weekdays"} and describe resolved trips only. Walking time is separate.`,
  );
  const series = keys.map((key, i) => [
    names[i],
    HOURS.map((h) => {
      let g = group(h),
        x = g?.[key];
      return good(g, x) ? x.q[q] / 60 : null;
    }),
    i ? red : black,
  ]);
  txt("percentile", level + " · min");
  html(
    "hourValues",
    table(
      ["Hour", ...names, "Local %", "Switch %"],
      HOURS.map((h) => {
        let g = group(h);
        return [
          pad(h) + ":00",
          ...keys.map((key) => minutes(g[key]?.q[q])),
          ...keys.map((key) => pc((g[key]?.n || 0) / g.total)),
        ];
      }),
      "Descriptive minutes and completeness",
    ),
  );
  state = {
    a,
    b,
    w,
    s,
    canAlt,
    change,
    level,
    dayName,
    limit,
    keys,
    group,
    plans,
    series,
    q,
  };
  risk();
}
function risk() {
  if (!state) return;
  const {
    a,
    b,
    w,
    s,
    canAlt,
    change,
    level,
    dayName,
    limit,
    keys,
    group,
    plans,
    series,
    q,
  } = state;
  const budget = num("budget"),
    t = limit - budget,
    h = Math.floor(t / 60),
    g = group(h);
  const all = canAlt ? ["local", "via" + s, "alt" + s] : keys;
  txt("budgetText", budget + " min");
  txt("riskHour", "Platform at " + clock(t));
  $("budget").style.background =
    `linear-gradient(to right, ${red} ${(budget - 5) / 0.55}%, #e5e6e3 0)`;
  $("budget").setAttribute("aria-valuetext", budget + " minutes");
  const late = (x) => (x ? 1 - x.cdf[budget] / x.n : null);
  html(
    "risks",
    keys
      .map((key, i) => {
        const x = g?.[key],
          ok = good(g, x);
        return `<div class="riskrow">${routeName(key)}<div><span style="width:${ok ? pc(late(x), 3) : "0"};background:${i ? red : black}"></span></div><b>${ok ? pc(late(x)) + " late" : "Withheld"}</b></div>`;
      })
      .join(""),
  );
  txt(
    "riskNote",
    "Share of resolved trips longer than " +
      budget +
      " minutes for the " +
      hourStr(h) +
      " platform hour. Excludes walking.",
  );
  const v = g?.[keys[1]],
    p = v?.pair,
    supported = paired(g, v);
  txt(
    "compareTitle",
    north ? "Local or express first?" : "What did the switch save?",
  );
  txt("comparisonHour", (w ? "Weekend" : "Weekday") + " · " + hourStr(h));
  const saved = (x) => (x.base - x.ride) / 60;
  html(
    "pairStats",
    supported
      ? stat(pc(p[1] / p[0]), "Faster via " + change + " St") +
          stat(
            fmt(Math.abs(saved(v)), 2) + " min",
            saved(v) >= 0 ? "Average time saved" : "Average time lost",
          ) +
          stat(cnt(p[0]), "Paired starts") +
          stat(pc(v.slow / p[0], 2), "Over 5 min slower")
      : '<div class="warn">Low paired coverage. The table gives descriptive results only.</div>',
  );
  const grid = all.map((key) => {
    const x = g?.[key],
      p = x?.pair,
      other = key !== "local" && key !== keys[1];
    return [
      other
        ? `<button data-switch="${key.startsWith("alt") ? 72 : 96}" title="Compare this option with staying on the 1">${routeName(key)} ↗</button>`
        : routeName(key),
      minutes(x?.q[0]),
      minutes(x?.q[2]),
      pc(late(x)),
      p ? cnt(p[0]) : "—",
      p ? signed(saved(x)) : "—",
      p ? pc(p[1] / p[0]) : "—",
      p ? pc(x.slow / p[0], 2) : "—",
    ];
  });
  html(
    "routes",
    table(
      [
        "Strategy",
        "P50 · min",
        "P95 · min",
        "Over " + budget + "m",
        "Pairs",
        "Min saved",
        "Faster",
        ">5m slower",
      ],
      grid,
      "Same start comparison",
    ),
  );
  let note =
    "The slider sets the common start hour. Time and risk use each route’s resolved trips. Savings compare with the 1 on matched starts. ";
  const c = g?.["common" + s];
  if (c && c[0])
    note += `On ${cnt(c[0])} starts with all three outcomes, 96 St beat 72 St ${cnt(c[2])} times, tied ${cnt(c[3])} times and lost ${cnt(c[4])} times.`;
  if (north) note += "Uptown, the two strategies board different first trains.";
  txt("routeNote", note);
  html(
    "trend",
    lineChart(
      HOURS.map(pad),
      series,
      "Time by departure hour",
      "",
      null,
      h - 6,
    ) +
      '<p class="small">New York platform hour. Gaps indicate low coverage. The highlighted hour follows the slider.</p>',
  );
  tripRows = all.map((key) => {
    const x = g?.[key],
      p = x?.pair,
      r = plans[keys.indexOf(key)];
    return {
      from: station(a),
      to: station(b),
      day: dayName,
      deadline: val("deadline"),
      entry_min: num("entry"),
      exit_min: num("exit"),
      connection_s: s,
      strategy: routeName(key),
      percentile: level,
      displayed: !!r,
      leave_at: r?.ok ? clock(r.m - num("entry")) : "",
      platform_at: r?.ok ? clock(r.m) : "",
      plan_status: r?.ok
        ? "issued"
        : !keys.includes(key)
          ? "not selected"
          : r
            ? "low coverage"
            : "unavailable",
      shared_platform_time: clock(t),
      budget_min: budget,
      total: g?.total,
      resolved: x?.n || 0,
      dates: x?.d || 0,
      median_s: x?.q[0],
      p95_s: x?.q[2],
      late_fraction: late(x),
      pairs: p?.[0],
      mean_saved_min: p ? saved(x) : "",
      wins: p?.[1],
      ties: p?.[2],
      over_five_slower: x?.slow,
    };
  });
}
function drawMap(a, b, change) {
  const map = $("map"),
    focused = document.activeElement?.dataset?.station;
  const mx = [96, 96, 96, 96, 96, 96, 96, 96, 79, 62, 62, 62, 62],
    y = (i) => 30 + i * 29.3;
  const xform = (i) => mx[i];
  const line = (lo, hi, dx = 0) =>
    mx
      .map((x, i) =>
        i < lo || i > hi ? "" : (i === lo ? "M" : "L") + (x + dx) + " " + y(i),
      )
      .join("");
  const start = Math.min(a, b) - 116,
    end = Math.max(a, b) - 116,
    transfer = change === 96 ? 4 : 7;
  let out = `<defs>
  <pattern id="roads" width="39" height="11" patternUnits="userSpaceOnUse" patternTransform="rotate(9)"><path d="M1 0V11M0 1H39" stroke="#fff" stroke-width="1.7" fill="none"/></pattern>
  </defs>
  <rect width="360" height="412" fill="#efeee6"/><rect width="360" height="412" fill="url(#roads)"/>
  <path d="M0 0H61L48 80 52 91 34 199 23 278 19 347 10 412H0" fill="#c4e1ea"/>
  <path d="M68 0L56 72 57 90 42 168 39 169 47 92 43 87 59 0Z" fill="#c1d9bf"/>
  <path d="M260 87L360 104V315L226 294Z" fill="#d3e5ca" stroke="#c1d7bf"/>
  <path d="M265 111l30 25 26 3 16 22-36 31-28 26-5 39 15 33M245 237l53 19 39-44 23-5M311 102l-7 37-12 35 4 61-9 51" stroke="#f2f5ea" opacity=".9" fill="none" stroke-width="2.2"/>
  <path d="M301 162l28-11 21 19-11 16-10-5-8 7-23-3-5-12z" fill="#b8d7df"/>
  <g fill="#557466" font-size="9" font-weight="600" text-anchor="middle" letter-spacing="1.1"><text x="309" y="210">CENTRAL</text><text x="309" y="222">PARK</text></g>
  <text transform="translate(27 143) rotate(-81)" font-style="italic" font-size="11" fill="#416779" letter-spacing="1.5" text-anchor="middle">Hudson River</text>
  <g stroke-linejoin="round" stroke-linecap="round" fill="none">
  <path d="${line(0, 12)}" stroke="#c1c3bf" stroke-width="6"/>
  <path d="${line(start, end)}" stroke="#dc3529" stroke-width="6"/>
  <path d="${line(transfer, end, 15)}" stroke="#dc3529" stroke-width="5" stroke-dasharray="6 5"/>
  </g>
  <g transform="translate(331 26)" fill="#333b38" text-anchor="middle"><text font-size="10" font-weight="bold">N</text><path d="M0 5l5 15-5-4-5 4Z"/></g>`;
  labels.forEach((name, i) => {
    const n = i + 116,
      selected = a === n || b === n,
      changeHere = i === transfer,
      clickable = offices.includes(n) || homes.includes(n);
    const x = xform(i),
      nameX = x + 32,
      yy = y(i);
    const weight = clickable || changeHere ? 650 : 450,
      active = selected || changeHere;
    const attr = clickable
      ? `role="button" tabindex="0" data-station="${n}" aria-pressed="${selected}" aria-label="Set ${(north ? offices : homes).includes(n) ? "origin" : "destination"} to ${esc(name)}"`
      : "";
    const interchange =
      (i === 4 || i === 7 || i === 11 || i === 12) && i >= transfer && i <= end;
    out += `<g ${attr}>
      <rect x="${x - 12}" y="${yy - 13}" width="${360 - x}" height="26" fill="transparent" opacity="0"/>
      ${interchange ? `<path d="M${x} ${yy}h15" stroke="#191d21" stroke-width="12" stroke-linecap="round"/><path d="M${x} ${yy}h15" stroke="white" stroke-width="7" stroke-linecap="round"/>` : `<circle cx="${x}" cy="${yy}" r="${selected ? 6 : 4.2}" fill="${i < start || i > end ? "#e1e2de" : "white"}" stroke="${i < start || i > end ? "#989d9c" : "#25292c"}" stroke-width="2.1"/>`}
      ${active ? `<rect x="${nameX - 7}" y="${yy - 11.5}" width="${Math.max(55, name.length * 7.5 + 15)}" height="23" rx="5" fill="${changeHere ? "#fdcf57" : "#191d21"}"/>` : ""}
      <text x="${nameX}" y="${yy + 4.3}" fill="${selected ? "white" : clickable || changeHere ? "#191d21" : "#575d5c"}" font-size="${active ? 13 : 12}" font-weight="${weight}">${esc(name)}</text>
      ${active ? `<text x="${x - 12}" text-anchor="end" y="${yy + 3.3}" fill="#30393c" font-size="9" font-weight="700">${n === a ? "FROM" : n === b ? "TO" : "SWITCH"}</text>` : ""}
    </g>`;
  });
  map.innerHTML = out;
  if (focused)
    map
      .querySelector('[data-station="' + focused + '"]')
      ?.focus({ preventScroll: true });
}
function pickStation(e) {
  const n = +e.target.closest("[data-station]")?.dataset.station;
  if (!n) return;
  $((north ? offices : homes).includes(n) ? "from" : "to").value = n;
  render();
}
$("map").onclick = pickStation;
$("map").onkeydown = (e) => {
  if (["Enter", " "].includes(e.key)) {
    e.preventDefault();
    pickStation(e);
  }
};
$("reverse").onclick = $("direction").onclick = reverse;
$("showMore").onclick = () => {
  $("more").hidden = !$("more").hidden;
  $("showMore").setAttribute("aria-expanded", !$("more").hidden);
};
$("reset").onclick = () => {
  HTMLFormElement.prototype.reset.call(tripForm);
  setOD(117, 127);
  $("budget").value = 20;
  $("more").hidden = true;
  $("showMore").setAttribute("aria-expanded", "false");
  render();
};
$("routes").onclick = (e) => {
  const station = e.target.dataset.switch;
  if (!station) return;
  $("change").value = station;
  render();
  $("routes").querySelector("button")?.focus({ preventScroll: true });
};
tripForm.onsubmit = (e) => e.preventDefault();
tripForm.oninput = render;
$("budget").oninput = risk;
setOD(117, 127);
render();
