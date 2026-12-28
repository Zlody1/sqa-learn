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

test("start page lists every task and navigates back and forth", async ({ page, request }) => {
  const errors = trackErrors(page);
  const response = await request.get("/api/tasks");
  expect(response.ok()).toBe(true);
  const tasks = (await response.json()) as TaskSummary[];
  expect(tasks.length).toBeGreaterThanOrEqual(3);

  await page.goto("/");
  await expect(page.getByRole("heading", { name: "SQA Learn" })).toBeVisible();

  for (const task of tasks) {
    const link = page.locator(`a.task-card[href="/tasks/${task.id}"]`);
    await expect(link).toBeVisible();
    await expect(link).toContainText(task.title);
  }
  await expectNoHorizontalOverflow(page);

  const first = tasks[0];
  expect(first).toBeTruthy();
  if (!first) return;

  await page.locator(`a.task-card[href="/tasks/${first.id}"]`).click();
  await expect(page).toHaveURL(new RegExp(`/tasks/${first.id}$`));
  await expect(page.getByRole("heading", { name: first.title })).toBeVisible();

  await page.getByRole("link", { name: "All tasks" }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("heading", { name: "SQA Learn" })).toBeVisible();
  expect(errors).toEqual([]);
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
