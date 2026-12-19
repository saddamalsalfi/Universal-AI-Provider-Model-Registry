import assert from "node:assert/strict";
import { chromium } from "playwright-core";
const {
  UAIREG_TEST_TOKEN,
  UAIREG_TEST_URL,
  OLD_ENDPOINT,
  NEW_ENDPOINT,
  ENDPOINT_SHOT,
} = process.env;
const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
  headless: true,
});
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 960 },
  });
  page.setDefaultTimeout(10000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("response", (r) => {
    if (r.status() >= 400) errors.push(r.status() + " " + r.url());
  });
  await page.goto(UAIREG_TEST_URL + "/?lang=ar");
  await page.fill("#token", UAIREG_TEST_TOKEN);
  await page.click("#login button");
  await page.waitForSelector(".catalog-model");
  assert.equal(await page.locator("#editEndpoint").count(), 0);
  await page.fill("#vendorQuery", "ClinePass");
  await page.click('[data-vendor="cline-pass"]');
  await page.waitForSelector("#editEndpoint");
  await page.waitForSelector(".catalog-model");
  assert.equal(await page.innerText("#approvedURL"), OLD_ENDPOINT);
  if (ENDPOINT_SHOT) await page.screenshot({ path: ENDPOINT_SHOT + "ar.png" });
  await page.click("#editEndpoint");
  assert.equal(await page.inputValue("#baseURL"), OLD_ENDPOINT);
  if (ENDPOINT_SHOT)
    await page.screenshot({ path: ENDPOINT_SHOT + "dialog-ar.png" });
  await page.fill("#confirmURL", NEW_ENDPOINT);
  assert.ok(await page.isDisabled("#modal .primary"));
  await page.fill("#confirmURL", OLD_ENDPOINT);
  await page.click("#modal .primary");
  await page.waitForSelector("#notice:not([hidden])");
  await page.click("#editEndpoint");
  await page.fill("#baseURL", NEW_ENDPOINT);
  await page.fill("#confirmURL", NEW_ENDPOINT);
  await page.click("#modal .primary");
  await page.waitForSelector("#accountMove");
  assert.equal(await page.innerText("#approvedURL"), NEW_ENDPOINT);
  assert.equal(await page.innerText("#boundURL"), OLD_ENDPOINT);
  await page.click("#accountRotate");
  assert.equal(await page.innerText(".destination"), OLD_ENDPOINT);
  await page.click("#cancel");
  await page.click("#vendorAdd");
  assert.equal(await page.innerText(".destination"), NEW_ENDPOINT);
  await page.click("#cancel");
  await page.click("#accountMove");
  await page.fill("#moveKey", "synthetic-browser-replacement");
  await page.click("#modal .primary");
  await page.waitForSelector("#accountTest");
  assert.equal(await page.locator("#accountMove").count(), 0);
  await page.click("#lang");
  await page.waitForSelector("#editEndpoint");
  assert.equal(await page.innerText("#editEndpoint"), "Edit endpoint");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.click("#editEndpoint");
  await page.click("#restoreEndpoint");
  assert.equal(await page.inputValue("#baseURL"), OLD_ENDPOINT);
  assert.ok(await page.isDisabled("#modal .primary"));
  assert.ok(
    await page.evaluate(
      () =>
        document.documentElement.scrollWidth <= innerWidth &&
        document.querySelector("#dialog").scrollWidth <=
          document.querySelector("#dialog").clientWidth,
    ),
  );
  await page.fill("#confirmURL", OLD_ENDPOINT);
  await page.click("#modal .primary");
  await page.waitForSelector("#accountMove");
  assert.equal(await page.innerText("#boundURL"), NEW_ENDPOINT);
  assert.deepEqual(errors, []);
  console.log("Endpoint UI: PASS");
} finally {
  await browser.close();
}
