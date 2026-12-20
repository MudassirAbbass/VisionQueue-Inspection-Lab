const assert = require("node:assert/strict");
const path = require("node:path");
const { chromium } = require("playwright");
async function verify(browser, port, directory, focus, detail) {
  const page = await browser.newPage({
    viewport: { width: 1380, height: 900 },
  });
  const faults = [];
  page.on("pageerror", (err) => faults.push(err.message));
  page.on("dialog", (d) => d.accept());
  page.setDefaultTimeout(8000);
  const nav = page.locator("nav a");
  const shot = async (i) => {
    const route = (await nav.nth(i).getAttribute("href")).slice(1);
    await page.evaluate(async () => {
      scrollTo(0, 0);
      await Promise.all([...document.images].map((x) => x.decode()));
    });
    if (process.env.CAPTURE)
      await page.screenshot({
        path: path.join(directory, route + ".jpg"),
        type: "jpeg",
        quality: 89,
      });
  };
  async function checkWidth() {
    const extra = await page.evaluate(
      () => document.documentElement.scrollWidth - innerWidth,
    );
    if (extra > 1) faults.push("overflow " + extra + "px on " + page.url());
  }
  async function request(button, url) {
    const [res] = await Promise.all([
      page.waitForResponse((r) => r.url().endsWith(url), { timeout: 90000 }),
      button.click(),
    ]);
    assert.equal(
      res.status(),
      200,
      url + " " + (res.ok() ? "" : await res.text()),
    );
    const out = await res.json();
    if (out.id)
      await page.waitForFunction(
        (id) => document.querySelector("#history").value === id,
        out.id,
      );
    await page.locator("#status:empty").waitFor({ state: "attached" });
    return out;
  }
  try {
    await page.goto("http://127.0.0.1:" + port);
    await page.locator("#measure").waitFor();
    const result = await request(page.locator("#measure"), "/study");
    assert(result.report.rows.length > 0);
    const file = page.locator("#trace .files a").first();
    assert(
      (
        await page.request.get(
          new URL(await file.getAttribute("href"), page.url()).href,
        )
      ).ok(),
    );
    await checkWidth();
    await shot(0);
    if (focus) await page.locator(focus).first().click();
    if (await page.locator("[data-do=label]").count()) {
      const reviewed = await request(
        page.locator("[data-do=label]").first(),
        "/review",
      );
      assert.equal(
        reviewed.report.photos.length,
        result.report.photos.length - 1,
      );
    }
    await nav.nth(1).click();
    if (detail) await page.locator(detail).first().click();
    await checkWidth();
    await shot(1);
    await nav.nth(2).click();
    await checkWidth();
    const custom = await request(page.locator("#run"), "/run");
    assert(custom.files.includes("report.json"));
    await page.locator("#res .files a").first().waitFor();
    await shot(2);
    await page.locator("#history").selectOption(result.id);
    await page.locator("#measure").waitFor();
    await page.setViewportSize({ width: 390, height: 844 });
    for (const i of [0, 1, 2]) {
      await nav.nth(i).click();
      await checkWidth();
    }
    for (const id of [custom.id, result.id]) {
      if ((await page.locator("#history").inputValue()) !== id) {
        await page.locator("#history").selectOption(id);
        await page.waitForFunction(
          (id) => document.querySelector("#history").value === id,
          id,
        );
      }
      await request(page.locator("#erase"), "/erase");
      await page.waitForFunction(
        (id) =>
          ![...document.querySelectorAll("#history option")].some(
            (o) => o.value === id,
          ),
        id,
      );
    }
    assert.deepEqual(faults, []);
    console.log(port, "PASS", result.files.join(", "));
  } catch (err) {
    console.log(
      port,
      "FAIL",
      err.message.slice(0, 330),
      faults,
      await page
        .locator("#status")
        .textContent()
        .catch(() => ""),
    );
    process.exitCode = 1;
  } finally {
    await page.close();
  }
}

(async () => {
  const b = await chromium.launch({ headless: true });
  try {
    await verify(
      b,
      8925,
      path.join(__dirname, "../guide/screenshots"),
      '[data-do="select"]',
      '[data-do="filter"]',
    );
  } finally {
    await b.close();
  }
})();
