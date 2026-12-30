// Opens every question of a paper in the running local site, with its answers, on a computer and a phone.
//   NODE_PATH=<repo>/frontend/node_modules node check_pages.cjs <id prefix> <screenshot folder>
const { mkdirSync } = require("node:fs");
const { chromium } = require("@playwright/test");

const [prefix, folder] = process.argv.slice(2);
const SITE = process.env.SITE ?? "http://localhost:5173";
const SIZES = { desktop: { width: 1000, height: 800 }, phone: { width: 320, height: 640 } };

async function check(browser, id, size) {
  const page = await browser.newPage({ viewport: SIZES[size] });
  const problems = [];
  page.on("pageerror", (error) => problems.push(error.message));
  page.on("console", (message) => message.type() === "error" && problems.push(message.text()));
  try {
    await page.goto(`${SITE}/tasks/${id}`);
    await page.getByRole("button", { name: "Show answers" }).click();
    await page.locator("article.answer").first().waitFor();
    await page.waitForLoadState("networkidle");
    problems.push(
      ...(await page.evaluate(() => {
        const found = [];
        for (const code of document.querySelectorAll(".broken-formula, .missing-block"))
          found.push(`not displayed: ${code.textContent}`);
        for (const image of document.images)
          if (!image.complete || !image.naturalWidth) found.push(`no picture: ${image.src}`);
        const extra = document.documentElement.scrollWidth - innerWidth;
        if (extra > 0) found.push(`the page is ${extra}px too wide`);
        // Wide content that is cut off, with no way to scroll to it.
        for (const maths of document.querySelectorAll(".katex")) {
          if (maths.getBoundingClientRect().right <= innerWidth) continue;
          let box = maths.parentElement;
          while (box && !["auto", "scroll"].includes(getComputedStyle(box).overflowX))
            box = box.parentElement;
          if (!box) found.push(`cut off: ${maths.querySelector("annotation")?.textContent}`);
        }
        return found;
      })),
    );
    await page.screenshot({ path: `${folder}/${id}-${size}.png`, fullPage: true });
  } catch (error) {
    problems.push(error.message);
  }
  await page.close();
  return problems.map((problem) => `${id} (${size}): ${problem}`);
}

(async () => {
  mkdirSync(folder, { recursive: true });
  const tasks = await (await fetch(`${SITE}/api/tasks`)).json();
  const jobs = tasks
    .filter((task) => task.id.startsWith(prefix))
    .flatMap((task) => Object.keys(SIZES).map((size) => [task.id, size]));
  const browser = await chromium.launch();
  const total = jobs.length;
  const problems = [];
  await Promise.all(
    [1, 2, 3, 4].map(async () => {
      for (let job = jobs.shift(); job; job = jobs.shift())
        problems.push(...(await check(browser, ...job)));
    }),
  );
  await browser.close();
  console.log(problems.sort().join("\n"));
  console.log(`${total} pages opened, ${problems.length} problems`);
  process.exitCode = total === 0 || problems.length > 0 ? 1 : 0;
})();
