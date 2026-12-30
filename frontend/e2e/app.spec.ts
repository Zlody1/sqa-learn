import { expect, test, type Page } from "@playwright/test";

interface TaskSummary {
  id: string;
  title: string;
  subject: string;
  level: string;
}

function trackErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(`pageerror: ${error.message}`));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(`console.error: ${message.text()}`);
  });
  page.on("response", (response) => {
    if (response.status() >= 400) {
      errors.push(`HTTP ${response.status()}: ${response.url()}`);
    }
  });
  return errors;
}

async function expectNoHorizontalOverflow(page: Page) {
  const overflow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
  }));
  expect(
    overflow.scrollWidth,
    `page scrolls sideways (${overflow.scrollWidth}px > ${overflow.innerWidth}px)`,
  ).toBeLessThanOrEqual(overflow.innerWidth);
}

/** The samples aren't from past papers, and the menu lists only those. */
async function showSamplesAsPastPaper(page: Page, samples: TaskSummary[]) {
  const json = samples.map((task) => ({ ...task, year: 2025, paper: "Paper 1" }));
  await page.route("**/api/tasks", (route) => route.fulfill({ json }));
}

test("a learner goes from the subjects to a task and back", async ({ page, request }) => {
  const errors = trackErrors(page);
  const samples = (await (await request.get("/api/tasks")).json()) as TaskSummary[];
  await showSamplesAsPastPaper(page, samples);
  const subjects = new Set(samples.map((task) => task.subject));

  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Choose a subject" })).toBeVisible();
  await expect(page.locator("main .menu-item")).toHaveCount(subjects.size);
  await expectNoHorizontalOverflow(page);

  await expect(page.getByRole("link", { name: "National 5" })).toBeHidden();
  await page.getByRole("link", { name: /^Physics/ }).click();
  await page.getByRole("link", { name: "Higher" }).click();
  await expect(page.getByText(/no past papers at Higher yet/)).toBeVisible();
  await page.getByRole("link", { name: "National 5" }).click();
  await expect(page).toHaveURL(/\/subjects\/physics\?level=national-5$/);
  await expect(page.getByRole("heading", { name: "Physics" })).toBeVisible();
  await expectNoHorizontalOverflow(page);

  await expect(page.getByRole("listbox")).toBeHidden();
  await page.getByRole("combobox", { name: "Topic" }).click();
  await expect(page.getByRole("option", { name: "Heat" })).toBeVisible();
  await page.keyboard.type("electr");
  await expect(page.getByRole("option", { name: "Heat" })).toBeHidden();
  await expectNoHorizontalOverflow(page);
  await page.getByRole("option", { name: "Electrical energy" }).click();
  await expect(page.getByRole("listbox")).toBeHidden();
  await expect(page.getByRole("status")).toHaveText("1 question found");
  await expectNoHorizontalOverflow(page);

  await page.getByRole("link", { name: /Testing a kettle/ }).click();
  await expect(page.getByRole("heading", { name: "Testing a kettle" })).toBeVisible();
  await page.getByRole("link", { name: "Back", exact: true }).click();
  await expect(page.getByRole("combobox", { name: "Topic" })).toHaveValue("Electrical energy");
  await page.goForward();
  await page.getByRole("link", { name: "Physics" }).click();
  await expect(page.getByRole("heading", { name: "Physics" })).toBeVisible();
  await page.getByRole("link", { name: "Subjects" }).click();
  await expect(page.getByRole("heading", { name: "Choose a subject" })).toBeVisible();
  expect(errors).toEqual([]);
});

test("Back leads to the subject after opening a question directly", async ({ page }) => {
  await page.goto("/tasks/kettle-test");
  await expect(page.getByRole("heading", { name: "Testing a kettle" })).toBeVisible();
  await page.getByRole("link", { name: "Back", exact: true }).click();
  await expect(page).toHaveURL(/\/subjects\/physics\?level=national-5$/);
});

test("a past paper opens with the keyboard and shows its questions", async ({ page }) => {
  // The samples aren't from past papers.
  const paper = { subject: "Physics", level: "National 5", topics: ["Waves"], year: 2025, paper: "Paper 1" };
  await page.route("**/api/tasks", (route) =>
    route.fulfill({
      json: [{ ...paper, id: "kettle-test", title: "A question", question_number: "1" }],
    }),
  );
  await page.goto("/subjects/physics");
  const question = page.getByRole("link", { name: "1. A question" });
  await expect(page.getByText("2025 Paper 1")).toBeVisible();
  await expect(question).toBeHidden();

  await page.locator("summary").focus();
  await page.keyboard.press("Enter");
  await expect(question).toBeVisible();
  await expectNoHorizontalOverflow(page);
});

test("every picture of a task is shown above its own question", async ({ page }) => {
  // No sample has a picture for each question, so its own picture is used twice.
  await page.route("**/api/tasks/island-map", async (route) => {
    const response = await route.fetch();
    const task = await response.json();
    const picture = task.blocks.find((block: { type: string }) => block.type === "image");
    const question = (text: string) => ({ type: "text", text, marks: 1, part: null });
    const blocks = [
      { ...picture, description: "First picture" },
      question("(a) First question"),
      { ...picture, description: "Second picture" },
      question("(b) Second question"),
    ];
    await route.fulfill({ response, json: { ...task, blocks } });
  });
  await page.goto("/tasks/island-map");

  const inOrder = [
    page.getByRole("img", { name: "First picture" }),
    page.getByText("(a) First question"),
    page.getByRole("img", { name: "Second picture" }),
    page.getByText("(b) Second question"),
  ];
  let previousBottom = 0;
  for (const item of inOrder) {
    await expect(item).toBeVisible();
    const { top, bottom } = await item.evaluate((element) => element.getBoundingClientRect());
    expect(top).toBeGreaterThanOrEqual(previousBottom);
    previousBottom = bottom;
  }
  for (const picture of await page.locator("article img").all()) {
    await expect(picture).not.toHaveJSProperty("naturalWidth", 0);
  }
  await expectNoHorizontalOverflow(page);
});

test("a past paper question shows its acknowledgement", async ({ page }) => {
  // The samples aren't from past papers.
  const source = `Made-up paper. ${"This content is acknowledged. ".repeat(8)}`.trim();
  await page.route("**/api/tasks/kettle-test", async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...(await response.json()), source } });
  });
  await page.goto("/tasks/kettle-test");
  await expect(page.getByText(`Source: ${source}`)).toBeVisible();
  await expectNoHorizontalOverflow(page);
});

test("every task page renders cleanly without overflow or broken assets", async ({
  page,
  request,
}) => {
  const response = await request.get("/api/tasks");
  expect(response.ok()).toBe(true);
  const tasks = (await response.json()) as TaskSummary[];

  for (const task of tasks) {
    const errors = trackErrors(page);
    await page.goto(`/tasks/${task.id}`);
    await expect(page.getByRole("heading", { name: task.title })).toBeVisible();
    await expect(page.locator(".broken-formula")).toHaveCount(0);
    await expect(page.locator(".missing-block")).toHaveCount(0);

    const images = page.locator("img");
    const imageCount = await images.count();
    for (let i = 0; i < imageCount; i++) {
      const loaded = await images.nth(i).evaluate(async (element) => {
        const img = element as HTMLImageElement;
        if (!img.complete) {
          await new Promise<void>((resolve) => {
            img.addEventListener("load", () => resolve(), { once: true });
            img.addEventListener("error", () => resolve(), { once: true });
          });
        }
        return {
          complete: img.complete,
          naturalWidth: img.naturalWidth,
          src: img.src,
          alt: img.alt,
        };
      });
      expect(loaded.complete && loaded.naturalWidth > 0, `image failed: ${loaded.src}`).toBe(true);
      expect(loaded.alt.trim(), `image without a description in ${task.id}`).not.toBe("");
    }

    const diagrams = await page.evaluate(() =>
      Array.from(document.querySelectorAll(".diagram")).map((diagram) => {
        const svg = diagram.querySelector("svg");
        const rect = svg?.getBoundingClientRect();
        const brokenMarkers = Array.from(diagram.querySelectorAll("line[marker-end]")).filter(
          (line) => {
            const match = /^url\(#(.+)\)$/.exec(line.getAttribute("marker-end") ?? "");
            return !match?.[1] || !svg?.querySelector(`marker[id="${match[1]}"]`);
          },
        ).length;
        const clippedLabels = Array.from(diagram.querySelectorAll<HTMLElement>(".label"))
          .map((label) => {
            const box = label.getBoundingClientRect();
            return { text: label.textContent, left: box.left, right: box.right };
          })
          .filter((box) => box.left < -1 || box.right > window.innerWidth + 1);
        return {
          width: rect?.width ?? 0,
          height: rect?.height ?? 0,
          description: diagram.getAttribute("aria-label")?.trim() ?? "",
          brokenMarkers,
          clippedLabels,
        };
      }),
    );

    for (const diagram of diagrams) {
      expect(diagram.width, `diagram width in ${task.id}`).toBeGreaterThan(0);
      expect(diagram.height, `diagram height in ${task.id}`).toBeGreaterThan(0);
      expect(diagram.description, `diagram without a description in ${task.id}`).not.toBe("");
      expect(diagram.brokenMarkers, `broken arrow marker in ${task.id}`).toBe(0);
      expect(diagram.clippedLabels, `clipped labels in ${task.id}`).toEqual([]);
    }

    await expectNoHorizontalOverflow(page);
    expect(errors, `errors on /tasks/${task.id}`).toEqual([]);
    page.removeAllListeners("pageerror");
    page.removeAllListeners("console");
    page.removeAllListeners("response");
  }
});

test("every task shows its answers cleanly", async ({ page, request }) => {
  const errors = trackErrors(page);
  const tasks = (await (await request.get("/api/tasks")).json()) as TaskSummary[];

  for (const task of tasks) {
    await page.goto(`/tasks/${task.id}`);
    await page.getByRole("button", { name: "Show answers" }).click();
    await expect(page.locator(".answer").first()).toBeVisible();
    await expect(page.locator(".broken-formula")).toHaveCount(0);
    await expect(page.locator(".missing-block")).toHaveCount(0);
    await expectNoHorizontalOverflow(page);
  }
  expect(errors).toEqual([]);
});

test("code in an answer keeps its lines and indentation", async ({ page }) => {
  await page.goto("/tasks/pond-bridge");
  await page.getByRole("button", { name: "Show answers" }).click();

  const code = page.locator(".right-answer li", { hasText: "print(rounded)" });
  await expect(code).toHaveCSS("white-space", "pre-wrap");
  expect(await code.innerText()).toBe("rounded = round(lilyArea, 1)\nprint(rounded)");
});

test("long formula scrolls inside its block on a narrow phone", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "phone", "narrow viewport only");
  await page.goto("/tasks/pond-bridge");
  await expect(page.getByRole("heading", { name: "A bridge across a pond" })).toBeVisible();

  const formulas = await page.evaluate(() =>
    Array.from(document.querySelectorAll<HTMLElement>(".formula")).map((el) => ({
      scrollWidth: el.scrollWidth,
      clientWidth: el.clientWidth,
    })),
  );
  expect(formulas.some((f) => f.scrollWidth > f.clientWidth)).toBe(true);
  await expectNoHorizontalOverflow(page);
});
