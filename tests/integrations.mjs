import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const url = process.env.UAIREG_TEST_URL,
  shot = process.env.INTEGRATION_SHOT;
const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
  headless: true,
});
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 944 },
  });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (msg) => {
    if (
      msg.type() === "error" &&
      msg.text().includes("Content Security Policy")
    )
      errors.push(msg.text().slice(0, 90));
  });
  page.setDefaultTimeout(9000);
  await page.goto(url + "/?lang=ar");
  await page.fill("#token", process.env.UAIREG_TEST_TOKEN);
  await page.click("#login button");
  await page.waitForSelector(".catalog-model");
  await page.click("#nav-integrations");
  await page.click("#hubNew");
  await page.fill("#appID", "portal");
  await page.fill("#appTitle", "بوابة الجامعة");
  await page.check("#allowsystem");
  await page
    .locator(".hub-access label")
    .filter({ hasText: "demo-chat" })
    .first()
    .click();
  await page
    .locator(".hub-access label")
    .filter({ hasText: "demo-embed" })
    .first()
    .click();
  await page.click("#modal .primary");
  await page.click("#keys0");
  await page.click("#issue");
  await page.click("#modal .primary");
  const key = await page.inputValue("#newSecret");
  assert.ok(key.startsWith("uai_key_"));
  await page.click("#keyDone");
  await page.waitForSelector("#newSecret", { state: "detached" });
  await page.click("#testApp0");
  await page.fill("#trialKey", key);
  await page.click("#listTrial");
  await page.locator("#trialResult").filter({ hasText: "demo-chat" }).waitFor();
  await page.check("#consentTest");
  await page.click("#runTrial");
  await page
    .locator("#trialResult")
    .filter({ hasText: "Mock: Hello" })
    .waitFor();
  assert.ok(!(await page.isChecked("#consentTest")));
  await page.click("#close");
  await page.waitForSelector("#trialKey", { state: "detached" });
  await page.click("#stats0");
  await page.locator("#hubBody td").filter({ hasText: "demo-chat" }).waitFor();
  await page.click("#appsTab");
  if (shot) {
    await page.waitForSelector("#notice", { state: "hidden" });
    await page.screenshot({ path: shot + "ar.png" });
  }
  await page.click("#code0");
  await page.selectOption("#hubOp", "chat");
  await page.selectOption("#hubLang", "Python");
  await page.selectOption("#hubTarget", { index: 1 });
  assert.match(await page.innerText("#example"), /\/v1\/runtime\/chat/);
  assert.ok(!(await page.innerText("#hubBody")).includes(key));
  if (shot)
    await page.screenshot({ path: shot + "rest-ar.png", fullPage: true });
  await page.click("#compatTab");
  assert.match(await page.innerText("#example"), /\/v1\/chat\/completions/);
  await page.click("#kitsTab");
  await page.waitForSelector("#kitSearch");
  assert.equal(await page.locator(".hub-kit").count(), 32);
  await page.fill("#kitSearch", "WordPress");
  assert.equal(await page.locator(".hub-kit").count(), 1);
  const [file] = await Promise.all([
    page.waitForEvent("download"),
    page.click("#download-wordpress"),
  ]);
  assert.equal(file.suggestedFilename(), "uaireg-wordpress.zip");
  assert.equal(await file.failure(), null);
  await page.click("#lang");
  await page.waitForSelector("#download-rest");
  if (shot) await page.screenshot({ path: shot + "sdk-en.png" });
  await page.setViewportSize({ width: 390, height: 844 });
  for (const tab of ["restTab", "statsTab", "appsTab", "kitsTab"]) {
    await page.click("#" + tab);
    if (tab === "kitsTab") await page.waitForSelector("#download-rest");
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      tab,
    );
  }
  await page.click("#appsTab");
  await page.click("#activate0");
  assert.equal(await page.inputValue("#app"), "portal");
  await page.goto(url + "/docs");
  await page.waitForSelector(".swagger-ui .opblock");
  assert.ok((await page.locator(".opblock").count()) >= 7);
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
