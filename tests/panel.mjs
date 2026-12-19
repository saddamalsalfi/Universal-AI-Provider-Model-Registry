import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createServer } from "node:net";
const external = process.env.UAIREG_TEST_URL;
const portFinder = createServer().listen(0, "127.0.0.1");
await once(portFinder, "listening");
const port = portFinder.address().port;
portFinder.close();
const url = external || "http://127.0.0.1:" + port;
const server = external
  ? null
  : spawn(
      process.env.PYTHON || "python",
      ["-m", "uaireg", "demo", "--panel", "--port", String(port)],
      { windowsHide: true, stdio: ["ignore", "ignore", "pipe"] },
    );
let browser;
try {
  if (server) {
    server.stderr.on("data", (d) => process.stderr.write(d));
    for (let i = 0; i < 150; i++) {
      if (server.exitCode !== null) throw Error("server exited");
      try {
        if ((await fetch(url)).ok) break;
      } catch {}
      await new Promise((r) => setTimeout(r, 200));
    }
  }
  browser = await chromium.launch({
    channel: process.env.CHROME_CHANNEL || "chrome",
    headless: true,
  });
  const page = await browser.newPage({
    viewport: { width: 1440, height: 950 },
  });
  page.setDefaultTimeout(15000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("response", (r) => {
    if (r.status() >= 400) console.error(r.url(), r.status());
  });
  await page.goto(url);
  if (external) {
    await page.fill("#token", process.env.UAIREG_TEST_TOKEN);
    await page.click("#login button");
  }
  await page.waitForSelector(".catalog-model");
  assert.ok((await page.locator(".vendor-list [data-vendor]").count()) > 300);
  assert.equal(await page.locator("#vendorTitle").textContent(), "OpenAI");
  await page.click("#nav-registry");
  await page.waitForSelector("tr.data");
  assert.equal(await page.locator("tr.data").count(), 4);
  assert.equal(
    await page.locator("[role=switch][aria-checked=true]").count(),
    2,
  );
  assert.equal(
    await page.locator("#chat0").getAttribute("aria-checked"),
    "true",
  );
  assert.equal(
    await page.locator("#system1").getAttribute("aria-checked"),
    "true",
  );
  assert.match(await page.locator("tr.data").nth(2).textContent(), /Denied/);
  assert.match(
    await page.locator("tr.data").nth(3).textContent(),
    /Quota exhausted/,
  );
  if (external)
    assert.equal(
      await page.locator("tr.data").first().getAttribute("data-id"),
      process.env.UAIREG_TEST_TARGET,
    );
  const shot = async (suffix) => {
    if (process.env.PANEL_SHOT)
      await page.screenshot({
        path: process.env.PANEL_SHOT + suffix + ".png",
        fullPage: true,
      });
  };
  await shot("en");
  await page.click("#lang");
  assert.equal(await page.locator("html").getAttribute("dir"), "rtl");
  assert.match(await page.locator("h1").textContent(), /سجل النماذج/);
  await shot("ar");
  await page.setViewportSize({ width: 390, height: 844 });
  assert.equal(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
    true,
  );
  await shot("mobile");
  if (external && process.env.UAIREG_MATRIX === "1") {
    await page.setViewportSize({ width: 1440, height: 950 });
    await page.click("#lang");
    const ids = await page
      .locator("tr.data")
      .evaluateAll((rows) => rows.map((r) => r.dataset.id));
    await page.check("#row0");
    for (const mode of ["connect", "use", "both"]) {
      for (const scope of ["all", "group", "selected", "model"]) {
        await page.selectOption("#scope", scope);
        if (scope === "group") await page.selectOption("#group", "sample");
        const expected =
          scope === "all"
            ? ids
            : scope === "group"
              ? ids.slice(0, 2)
              : ids.slice(0, 1);
        await page.click("#" + mode);
        await page.waitForSelector("#budget");
        assert.equal(
          await page.locator("dialog tbody tr").count(),
          expected.length,
        );
        const done = page.waitForResponse(
          async (res) =>
            res.url().includes("/checks/run_") &&
            res.request().method() === "GET" &&
            (await res.json()).state === "completed",
        );
        const reload = page.waitForResponse((res) =>
          res.url().endsWith("/activations"),
        );
        await page.click("#modal .primary");
        const result = await (await done).json();
        assert.deepEqual(
          result.plan.map((r) => r.target_id),
          expected,
        );
        assert.deepEqual(
          result.results.map((r) => r.target_id),
          mode === "both" ? [...expected, ...expected] : expected,
        );
        assert.equal(result.input.scope.type, scope);
        await reload;
        await page.waitForSelector("dialog", { state: "hidden" });
        await page.waitForSelector("#notice");
      }
    }
  }
  if (!external) {
    await page.click("#lang");
    await page.check("#row0");
    await page.click("#both");
    await page.waitForSelector("#budget");
    assert.equal(await page.locator("dialog tbody tr").count(), 1);
    await page.click("#modal .primary");
    await page.waitForSelector("dialog", { state: "hidden" });
    await page.waitForSelector("#notice");
    await page.click("#chat0");
    await page.click("#save");
    await page.waitForSelector("#save:disabled");
    await page.reload();
    await page.click("#nav-registry");
    await page.waitForSelector("#chat0[aria-checked=false]");
    await page.click("#nav-connections");
    await page.click("#add");
    await page.waitForSelector("input[type=password]");
    await page.click("#cancel");
  }
  assert.deepEqual(errors, []);
  console.log("Panel: PASS");
} finally {
  if (browser) await browser.close();
  if (server) server.kill();
}
