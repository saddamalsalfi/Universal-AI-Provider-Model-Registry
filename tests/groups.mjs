import assert from "node:assert/strict";
import { chromium } from "playwright-core";

const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
  headless: true,
});
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 970 },
  });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("response", (r) => {
    if (r.status() >= 400) errors.push(r.url() + " " + r.status());
  });
  page.setDefaultTimeout(12000);
  await page.goto(process.env.UAIREG_TEST_URL);
  await page.fill("#token", process.env.UAIREG_TEST_TOKEN);
  await page.click("#login button");
  await page.waitForSelector(".catalog-model");
  await page.click("#nav-registry");
  await page.waitForSelector("#favorite0");
  await page.click("#favorite0");
  await page.waitForSelector("#favorite0[aria-pressed=true]");
  await page.click("#later1");
  await page.waitForSelector("#later1[aria-pressed=true]");
  assert.equal(await page.getAttribute("#chat0", "aria-checked"), "true");
  await page.click("#nav-groups");
  await page.waitForSelector("#families");
  assert.equal(await page.locator("[data-section]").count(), 12);
  const open = (id) =>
    page.locator('#directoryGroups [data-open="' + id + '"]');
  assert.match(await open("auto.personal.favorite").innerText(), /Favorites/);
  assert.equal(
    await open("auto.active.system").locator(".group-total").innerText(),
    "1",
  );
  const shot = async (name) => {
    if (process.env.GROUP_SHOT)
      await page.screenshot({ path: process.env.GROUP_SHOT + name + ".png" });
  };
  await shot("en");
  await page.click("#lang");
  assert.equal(await page.getAttribute("html", "dir"), "rtl");
  assert.match(await open("auto.type.code").innerText(), /البرمجة/);
  await shot("ar");
  await page.setViewportSize({ width: 390, height: 844 });
  assert.ok(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  await shot("mobile");
  await page.setViewportSize({ width: 1440, height: 970 });
  await page.fill("#groupSearch", "البرمجة");
  assert.equal(await page.locator("#directoryGroups [data-open]").count(), 1);
  await page.fill("#groupSearch", "");
  await page.click('[data-section="personal"]');
  assert.equal(await page.locator("#directoryGroups [data-open]").count(), 2);
  await open("auto.personal.favorite").click();
  await page.waitForSelector("#groupBanner bdi");
  assert.equal(await page.locator("tr.data").count(), 1);
  assert.equal(await page.inputValue("#group"), "auto.personal.favorite");
  await page.click("#connect");
  await page.waitForSelector("#budget");
  assert.equal(await page.locator("dialog tbody tr").count(), 1);
  await page.click("#cancel");
  await page.click("#favorite0");
  await page.waitForSelector("#grid .empty");
  assert.equal(await page.isDisabled("#both"), true);
  await page.click("#backGroups");
  await page.waitForSelector("#hideEmpty");
  await page.check("#hideEmpty");
  assert.equal(await open("auto.personal.favorite").count(), 0);
  await page.click("#create");
  await page.fill("#newGroup", "manual-test");
  await page.check("#member0");
  await page.click("#modal .primary");
  await open("manual-test").waitFor();
  assert.equal(await page.locator("#directoryGroups [data-remove]").count(), 1);
  page.once("dialog", (d) => d.accept());
  await page.click('[data-remove="manual-test"]');
  await open("manual-test").waitFor({ state: "detached" });
  await open("auto.provider.gemini").click();
  await page.waitForSelector("#groupBanner bdi");
  assert.equal(await page.locator("tr.data").count(), 3);
  assert.deepEqual(errors, []);
  console.log("Groups: PASS");
} finally {
  await browser.close();
}
