/* Exercise the public document over file:// with network access disabled. */
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs/promises");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright");
const url = pathToFileURL(path.resolve(__dirname, "../docs/index.html")).href;
async function exercise(browser, width) {
  const page = await browser.newPage({
    viewport: { width, height: 900 },
    locale: "en-US",
    offline: true,
    hasTouch: width < 600,
  });
  const errors = [];
  page.setDefaultTimeout(5000);
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (r) => {
    if (r.url().startsWith("http")) errors.push(r.url());
  });
  const el = (id) => page.locator("#" + id);
  const set = (id, x) => el(id).selectOption(x);
  const get = (id) => el(id).innerText();
  const clocks = () => page.locator(".clock").allTextContents();
  const click = (id) => el(id).click();
  const fit = async () =>
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      "Document overflow at " + width,
    );
  const tab = async (id) => {
    await page.locator('nav a[href="#' + id + '"]').click();
    await el(id).waitFor();
    await fit();
  };
  await page.goto(url);
  if (width === 1440) {
    // Compare every eligible start with a forward search over the complete domain.
    const checks = await page.evaluate(() => {
      let n = 0;
      if (!pass(90, 100, 20) || pass(89, 100, 20) || pass(90, 100, 19))
        throw Error("Gate boundary");
      for (const home of homes)
        for (const work of offices)
          for (const back of [false, true]) {
            const a = back ? work : home,
              b = back ? home : work;
            for (const w of [0, 1]) {
              const group = (h) => getGroup(a, b, w, h, back);
              for (const key of [
                "local",
                "via15",
                "via45",
                "via90",
                ...(!back && b !== 123 ? ["alt15", "alt45", "alt90"] : []),
              ])
                for (const q of [0, 1, 2]) {
                  const cells = HOURS.map((h) => group(h)[key]);
                  for (const goal of [
                    450, 465, 479, 480, 501, 540, 560, 610, 750, 1019, 1080,
                    1200, 1319,
                  ]) {
                    const p = plan(goal, key, q, group);
                    let latest = null;
                    for (let m = goal - 90; m < goal; m++) {
                      const v = cells[Math.floor(m / 60) - 6];
                      if (v && m * 60 + v.q[q] <= goal * 60) latest = m;
                    }
                    if ((p?.m ?? null) !== latest)
                      throw Error("Incorrect plan for " + a + " / " + b);
                    if (p && p.ok !== (p.v.d >= 20 && p.v.n / p.g.total >= 0.9))
                      throw Error("Incorrect suppression");
                    n++;
                  }
                }
            }
          }
      return n;
    });
    assert.equal(checks, 9360);
    console.log("PASS", checks, "route, day, percentile and deadline cases");
  }

  await fit();
  assert.deepEqual(await clocks(), ["08:37", "08:39"]);
  assert.match(await get("pairStats"), /89.5%/);
  assert.match(await get("pairStats"), /2.31 min/);
  assert.match(await get("pairStats"), /5,801/);
  assert.match(await get("risks"), /16.5% late/);
  assert.match(await get("risks"), /7.3% late/);
  await set("day", "Saturday");
  assert.deepEqual(await clocks(), ["—", "—"]);
  assert.match(await get("quantiles"), /1,018/);
  await set("day", "Tuesday");
  await click("showMore");
  await el("entry").fill("6");
  await el("exit").fill("9");
  assert.deepEqual(await clocks(), ["08:22", "08:24"]);
  await el("entry").fill("46");
  assert.ok(await el("error").isVisible());
  await el("entry").fill("0");
  await el("exit").fill("0");
  await el("deadline").fill("07:59");
  assert.ok(await el("error").isVisible());
  await el("deadline").fill("08:21");
  assert.deepEqual(await clocks(), ["07:58", "08:00"]);
  assert.match(await get("riskHour"), /08:01/);
  await el("budget").press("ArrowRight");
  await el("budget").press("ArrowRight");
  assert.match(await get("riskHour"), /07:59/);
  assert.match(await get("comparisonHour"), /07:00/);
  assert.deepEqual(await clocks(), ["07:58", "08:00"]);
  await el("deadline").fill("09:00");
  for (const [s, t] of [
    ["15", "08:39"],
    ["90", "08:38"],
    ["45", "08:39"],
  ]) {
    await set("cross", s);
    assert.equal((await clocks())[1], t);
  }
  await set("change", "72");
  assert.deepEqual(await clocks(), ["08:37", "08:36"]);
  await set("to", "123");
  assert.ok(await el("change").isDisabled());
  assert.equal(await el("change").inputValue(), "96");
  const station = page.locator('[data-station="127"]');
  await station.press("Enter");
  assert.equal(await el("to").inputValue(), "127");
  assert.equal(
    await page.evaluate(() => document.activeElement.dataset.station),
    "127",
  );
  await page.locator('[data-station="116"]').press("Space");
  assert.equal(await el("from").inputValue(), "116");
  await click("reset");
  await click("reverse");
  await el("deadline").fill("18:00");
  assert.deepEqual(await clocks(), ["—", "17:32"]);
  assert.ok(await el("map").isVisible());
  await click("reset");
  await set("level", "0");
  assert.deepEqual(await clocks(), ["08:41", "08:44"]);
  await set("level", "1");
  assert.deepEqual(await clocks(), ["08:40", "08:42"]);
  await click("reset");
  await click("export");
  const dl = page.waitForEvent("download");
  await page.locator("#files button").first().click();
  const file = await dl;
  assert.match(file.suggestedFilename(), /planner/);
  const csv = await fs.readFile(await file.path(), "utf8");
  assert.match(csv, /08:39/);
  assert.match(csv, /5801/);
  assert.equal(csv.split("\n").length, 4);
  await tab("evidence");
  assert.match(await get("matched"), /18 \/ 20/);
  await click("allStarts");
  assert.equal(await page.locator("#matched tbody tr").count(), 26);
  await set("goalSet", "single");
  assert.match(await get("deadlines"), /17:32/);
  assert.match(await get("calCaption"), /95.06%/);
  await set("gate", "95");
  assert.match(await get("gateData"), /400/);
  await set("segment", "weekend");
  assert.match(await get("gateData"), /No eligible plans/);
  await set("model", "quantile_gbm");
  await set("target", "0.8");
  assert.equal(await page.locator("#calData tbody tr").count(), 12);
  assert.equal(await page.locator("#calendar button").count(), 140);
  await page.locator('#calendar [data-date="2026-10-31"]').press("ArrowRight");
  assert.match(await get("dateInfo"), /November 1/);
  assert.match(await get("dateInfo"), /202615842/);
  if (width < 600) {
    await el("monthChoice").selectOption("December");
    assert.match(await get("dateInfo"), /December 1/);
  }
  await set("waitDay", "1");
  await set("waitMetric", "missing");
  assert.match(await get("waitMap"), /%/);
  await tab("commute");
  assert.match(await get("annualResult"), /9.3 hours/);
  assert.match(await get("homeComparison"), /08:22/);
  assert.match(await get("homeComparison"), /08:24/);
  await page.locator("#homePanel summary").click();
  await el("extra117").fill("13");
  assert.match(await get("homeComparison"), /08:15/);
  await click("equalWalk");
  assert.match(await get("homeComparison"), /08:22/);
  await set("legs", "back");
  assert.ok(await el("homePanel").isHidden());
  await set("legs", "both");
  await set("backHour", "17");
  assert.match(await get("annualResult"), /84.7%/);
  await set("legs", "out");
  assert.match(await get("annualResult"), /7.7 hours/);
  await el("days").fill("100");
  assert.match(await get("annualResult"), /3.9 hours/);
  await set("outSwitch", "alt");
  assert.match(await get("annualResult"), /added/);
  await set("work", "123");
  assert.ok(await el("outSwitch").isDisabled());
  await el("days").fill("0");
  assert.match(await get("annualResult"), /Enter 1/);
  await tab("study");
  await click("example");
  await el("planner").waitFor();
  assert.deepEqual(await clocks(), ["08:22", "08:24"]);
  await fit();
  assert.deepEqual(errors, []);
  console.log(
    "PASS",
    width,
    "px · all four views, keyboard, CSV, no network requests",
  );
  await page.close();
}
(async () => {
  const browser = await chromium.launch({
    channel: process.env.SUBWAY_BROWSER || "chrome",
    headless: true,
  });
  try {
    console.log("Browser", browser.version());
    for (const width of [1440, 1024, 768, 390, 320])
      await exercise(browser, width);
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
