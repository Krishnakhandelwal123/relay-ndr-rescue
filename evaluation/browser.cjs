// Only against integration.web_demo with a fresh synthetic database.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const origin =
  process.env.RELAY_QA === "1"
    ? "http://127.0.0.1:5174"
    : "http://127.0.0.1:5173";
const seen = new Set();
const button = (p, name) => p.getByRole("button", { name, exact: true });
const link = (p, name) => p.getByRole("link", { name, exact: true });
async function shot(p, name) {
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(450);
  const overflow = await p.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  assert.ok(overflow <= 1, name + " overflows by " + overflow);
  await p.screenshot({ path: ".local/" + name + ".png" });
  seen.add(name);
}
async function run() {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  const page = await browser.newPage({
    viewport: { width: 1440, height: 900 },
  });
  page.setDefaultTimeout(35000);
  const failures = [];
  function monitor(p) {
    p.on("pageerror", (err) => failures.push(err.name));
    p.on("console", (msg) => {
      if (
        msg.type() === "error" &&
        !/Failed to load resource:.*(401|ERR_FAILED)/.test(msg.text())
      )
        failures.push("unexpected console error");
    });
  }
  monitor(page);
  try {
    await page.goto(origin);
    const icon = await page.locator('link[rel="icon"]').getAttribute("href");
    assert.equal(icon, "/relay.svg");
    assert.equal((await page.request.get(origin + icon)).status(), 200);
    await page.getByLabel("Username").waitFor();
    await shot(page, "entry");
    await page.keyboard.press("Tab");
    assert.ok(
      await page.evaluate(() => document.activeElement.tagName === "BUTTON"),
    );
    await page.getByLabel("Username").fill("lead");
    await page.getByLabel("Passphrase").fill(process.env.PILOT_PASS);
    await page.keyboard.press("Enter");
    await page.getByText("NDR events", { exact: true }).first().waitFor();
    await shot(page, "overview");
    await button(page, "dark theme").click();
    await shot(page, "dark");
    await button(page, "light theme").click();
    await link(page, "Shipments").click();
    await button(page, "Next page").click();
    await page.getByText(/Page 2 of/).waitFor();
    await button(page, "Filters").click();
    await page.getByLabel("All reasons").selectOption("ADDRESS_ISSUE");
    await page.locator(".listrow").first().waitFor();
    assert.ok(
      (await page.locator(".listrow").allTextContents()).every((v) =>
        v.includes("Address issue"),
      ),
    );
    await button(page, "Clear").click();
    await button(page, "Filters").click();
    await page.getByText("112 cases").waitFor();
    await shot(page, "shipments");
    await page.setViewportSize({ width: 768, height: 1024 });
    await shot(page, "tablet");
    await button(page, "Navigation").click();
    await page.keyboard.press("Escape");
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.route("**/api/ops/cases", (r) => r.abort(), { times: 1 });
    await page.getByLabel("Shipment number").fill("DEMO8000");
    await button(page, "Search").click();
    await button(page, "Retry").click();
    await page.getByText("1 case", { exact: true }).waitFor();
    console.log(
      "PASS sign-in, keyboard, overview, theme, pagination, filter, mobile menu, retry",
    );
    async function open(i) {
      await page.goto(origin + "/ops/shipments");
      await page.getByLabel("Shipment number").fill("DEMO" + i);
      await button(page, "Search").click();
      await page.getByText("1 case", { exact: true }).waitFor();
      await page.locator(".listrow a").first().click();
      await page
        .locator(".threadhead")
        .filter({ hasText: String(i) })
        .waitFor();
    }
    async function customer(i) {
      await open(i);
      await page
        .locator(".context:not(.mobilecontext)")
        .getByText("Create customer link")
        .click();
      const url = await link(page, "Open customer chat").getAttribute("href");
      await button(page, "Close").click();
      const p = await browser.newPage({
        viewport: { width: 390, height: 844 },
      });
      p.setDefaultTimeout(35000);
      monitor(p);
      await p.goto(origin + url);
      await p.locator(".bubble").first().waitFor();
      assert.equal(p.url(), origin + "/chat");
      return p;
    }
    async function send(p, text) {
      const bubbles = p.locator(".bubble");
      const count = await bubbles.count();
      await p.getByLabel("Message", { exact: true }).fill(text);
      await button(p, "Send message").click();
      await bubbles.nth(count + 1).waitFor();
    }
    const en = await customer(8000);
    for (const lang of ["hi", "en"]) {
      const before = await en.locator(".bubble").count();
      await en.getByLabel("Language", { exact: true }).selectOption(lang);
      await en
        .locator(".bubble")
        .nth(before + 1)
        .waitFor();
      assert.equal(
        await en.getByLabel("Language", { exact: true }).inputValue(),
        lang,
      );
    }
    await en.getByLabel("Delivery date").selectOption({ index: 1 });
    await button(en, "morning").click();
    await button(en, "Confirm change").waitFor();
    await shot(en, "mobile");
    await button(en, "Confirm change").click();
    await en.getByText("Delivery decision verified").waitFor();
    await page
      .getByText("Delivery rescheduled", { exact: false })
      .first()
      .waitFor();
    await shot(page, "workspace");
    await en.close();
    for (const [i, first, second, yes, check] of [
      [8001, "kal subah", "kal shaam", "haan", /shaam/],
      [8002, "कल सुबह", null, "हाँ", /सुबह/],
      [8003, "நாளை காலை", null, "ஆம்", /காலை/],
    ]) {
      const p = await customer(i);
      const choices = await p
        .getByLabel("Delivery date")
        .locator("option")
        .allTextContents();
      if (!choices.length) throw Error("No eligible date");
      const next = await p
        .getByLabel("Delivery date")
        .locator("option")
        .nth(1)
        .getAttribute("value");
      const date = new Date(next + "T12:00:00Z");
      const today = new Date(Date.now() + 19800000).toISOString().slice(0, 10);
      const sunday =
        new Date(Date.parse(today + "T12:00:00Z") + 86400000).getUTCDay() === 0;
      assert.ok(Number.isFinite(date.getTime()));
      const adjust = (text) =>
        sunday ? text.replace(/^(?:kal|कल|நாளை)/, next) : text;
      await send(p, adjust(first));
      if (second) await send(p, adjust(second));
      assert.match(await p.locator(".bubble").last().innerText(), check);
      if (i === 8003) await shot(p, "tamil");
      await send(p, yes);
      await p.getByText("Delivery decision verified").waitFor();
      await p.close();
    }
    console.log("PASS English, Hinglish correction, Hindi and Tamil recovery");
    const address = await customer(8004);
    await send(address, "12 Example Street, near Museum, city Pune, PIN 12345");
    await address.getByText(/six-digit/).waitFor();
    await send(address, "123456");
    await address.getByText(/Update the address/).waitFor();
    await send(address, "yes");
    await address.getByText("Delivery decision verified").waitFor();
    await address.close();
    const human = await customer(8005);
    await button(page, "Take over").click();
    await button(page, "Confirm").click();
    await page.getByLabel("Select a reply").selectOption("redirect");
    await button(page, "Send").click();
    await human.locator(".bubble.operator").waitFor();
    await page.getByLabel("Select a reply").selectOption("human");
    await page.locator(".mini").filter({ hasText: "8006" }).first().click();
    await page.locator(".threadhead").filter({ hasText: "8006" }).waitFor();
    assert.equal(await page.getByLabel("Select a reply").count(), 0);
    await open(8005);
    await button(page, "Return to AI").click();
    await button(page, "Confirm").click();
    await button(page, "Take over").waitFor();
    await button(human, "Stop messages").click();
    await human.getByText("Messages stopped").waitFor();
    await page.getByText(/Replies disabled/).waitFor();
    assert.equal(await button(page, "Take over").count(), 0);
    await human.close();
    for (const [number, action] of [
      [8070, "Switch to prepaid"],
      [8006, "Return order"],
    ]) {
      const chat = await customer(number);
      await button(chat, action).click();
      await chat
        .getByRole("button", { name: /Confirm change|Haan, confirm/i })
        .click();
      await chat.getByText("Delivery decision verified").waitFor();
      await chat.close();
      console.log("PASS", action);
    }
    await open(8008);
    assert.equal(await page.locator(".bubble.bot").count(), 2);
    await link(page, "Reconciliation").click();
    await page
      .locator(".listrow button")
      .filter({ hasText: "Manual review" })
      .first()
      .click();
    await button(page, "Check TMS evidence").click();
    await page.getByText(/ledger is unchanged/).waitFor();
    await shot(page, "review");
    await button(page, "Close").click();
    await link(page, "Brand settings").click();
    await page.getByLabel("Tone").first().selectOption("warm");
    await button(page, "Save settings").first().click();
    await page.getByText(/Saved · revision/).waitFor();
    await shot(page, "brands");
    await link(page, "Evaluation").click();
    await page.getByText("300 / 300").waitFor();
    await shot(page, "evaluation");
    await button(page, "Sign out").click();
    await page.getByLabel("Username").waitFor();
    assert.equal(failures.length, 0);
    console.log(
      "PASS PIN correction, operator ownership, selection, STOP, reminder, read-only evidence, brand settings, report, logout",
    );
    console.log("screens", Array.from(seen));
  } catch (e) {
    console.log("screens", Array.from(seen));
    if (!(await page.locator("dialog").count()))
      await page.screenshot({ path: ".local/browser-error.png" });
    throw e;
  } finally {
    await browser.close();
  }
}
run().catch((e) => {
  console.error(e.message.split("Call log")[0].slice(0, 320));
  process.exitCode = 1;
});
