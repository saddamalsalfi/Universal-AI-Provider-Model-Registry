import assert from "node:assert/strict";
import { chromium } from "playwright-core";
const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
  headless: true,
});
try {
  const page = await browser.newPage({
    viewport: { width: 1460, height: 980 },
  });
  page.setDefaultTimeout(12000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("response", (r) => {
    if (r.status() >= 400) errors.push(r.url() + " " + r.status());
  });
  const shot = async (name) => {
    if (process.env.CATALOG_SHOT)
      await page.screenshot({
        path: process.env.CATALOG_SHOT + name + ".png",
        fullPage: true,
      });
  };
  await page.goto(process.env.UAIREG_TEST_URL);
  await page.fill("#token", process.env.UAIREG_TEST_PASSWORD);
  await page.click("#login button");
  await page.waitForSelector(".catalog-model");
  assert.ok((await page.locator("[data-vendor]").count()) > 300);
  assert.equal(await page.locator("#vendorTitle").textContent(), "OpenAI");
  assert.ok(
    await page.evaluate(() => document.documentElement.scrollHeight < 1800),
  );
  await shot("en");
  await page.click("#lang");
  await page.waitForSelector(".catalog-model");
  assert.equal(await page.getAttribute("html", "dir"), "rtl");
  await shot("ar");
  await page.setViewportSize({ width: 390, height: 844 });
  await shot("mobile");
  assert.ok(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  await page.setViewportSize({ width: 1460, height: 980 });
  await page.click("#lang");
  await page.waitForSelector(".catalog-model");
  const first = await page.locator("#modelInfo0").textContent();
  await page.click("#nextCatalog");
  await page.waitForFunction(
    (a) => document.querySelector("#modelInfo0").textContent !== a,
    first,
  );
  await page.fill("#vendorQuery", "Anthropic");
  await page.click('[data-vendor="anthropic"]');
  await page.waitForSelector(".catalog-model");
  assert.match(await page.innerText("#vendorTitle"), /Claude|Anthropic/);
  await page.click("#everyModel");
  await page.fill("#modelQuery", "gpt-5.4");
  await page.waitForFunction(() =>
    document
      .querySelector(".catalog-model")
      ?.innerText.toLowerCase()
      .includes("gpt-5.4"),
  );
  await page.fill("#vendorQuery", "OpenAI");
  await page.click('[data-vendor="openai"]');
  await page.waitForSelector(".catalog-model");
  await page.click("#vendorAdd");
  assert.equal(await page.locator("#secret").getAttribute("type"), "password");
  assert.equal(await page.inputValue("#provider"), "openai");
  await page.fill("#secret", "fixture-catalog-value");
  await page.click("#modal .primary");
  await page.waitForSelector("#accountTest");
  assert.ok(!(await page.content()).includes("fixture-catalog-value"));
  await page.click("#accountTest");
  await page.waitForFunction(
    () => document.getElementById("notice").textContent === "Provider only",
  );
  await page.click("#modelInfo0");
  await page.waitForSelector("#linkModel");
  assert.ok((await page.locator(".properties dt").count()) >= 12);
  await page.click("#linkModel");
  await page.waitForSelector("tr.data");
  assert.equal(await page.locator("tr.data").count(), 1);
  assert.equal(
    await page.locator("[role=switch][aria-checked=true]").count(),
    0,
  );
  await page.click("#nav-catalog");
  await page.waitForSelector("#accountFetch");
  await page.click("#accountFetch");
  await page.waitForSelector("tr.data");
  assert.ok((await page.innerText("#grid")).includes("gpt-5.4"));
  assert.deepEqual(errors, []);
  console.log("Catalog: PASS");
} finally {
  await browser.close();
}
