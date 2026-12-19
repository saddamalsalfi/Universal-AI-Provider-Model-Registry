import assert from "node:assert/strict";
import { chromium } from "playwright-core";
const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
  headless: true,
});
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 920 },
  });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("response", (r) => {
    if (r.status() >= 400) errors.push(r.url() + " " + r.status());
  });
  page.setDefaultTimeout(14000);
  const login = async () => {
    await page.goto(process.env.UAIREG_TEST_URL + "/?lang=ar");
    await page.fill("#token", process.env.UAIREG_TEST_TOKEN);
    await page.click("#login button");
    await page.waitForSelector(".catalog-model");
    await page.click("#nav-registry");
    await page.waitForSelector("tr.data");
  };
  await login();
  assert.equal(await page.locator("#chat0").isDisabled(), true);
  assert.match(await page.innerText("tr.data"), /التكلفة غير معتمدة/);
  await page.click("#probe0");
  await page.waitForSelector("#approveOnce");
  assert.ok(await page.isDisabled("#modal .primary"));
  await page.click("#cancel");
  await page.check("#row0");
  await page.click("#use");
  await page.waitForSelector("#approveOnce");
  assert.equal(await page.inputValue("#budget"), "0.000060");
  assert.ok(await page.isDisabled("#modal .primary"));
  await page.check("#approveOnce");
  await page.fill("#budget", "0");
  assert.ok(!(await page.isChecked("#approveOnce")));
  assert.ok(await page.isDisabled("#modal .primary"));
  await page.fill("#budget", "0.000060");
  await page.setViewportSize({ width: 390, height: 844 });
  assert.ok(
    await page
      .locator("#dialog")
      .evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
  );
  await page.setViewportSize({ width: 1440, height: 920 });
  if (process.env.PROBE_SHOT)
    await page.screenshot({ path: process.env.PROBE_SHOT });
  await page.check("#approveOnce");
  await page.click("#modal .primary");
  await page.waitForSelector("#chat0:enabled");
  assert.match(await page.innerText("tr.data"), /متاح/);
  await page.click("#chat0");
  await page.click("#save");
  await page.waitForSelector("#save:disabled");
  await login();
  assert.equal(await page.getAttribute("#chat0", "aria-checked"), "true");
  assert.deepEqual(errors, []);
  console.log("Probe and activation: PASS");
} finally {
  await browser.close();
}
