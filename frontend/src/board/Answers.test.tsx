import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import type { Answer, Task } from "../tasks";
import { Answers } from "./Answers";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const shared = {
  part: null,
  expected: [],
  not_accepted: [],
  cancelling: [],
  common_responses: [],
  marking_notes: [],
};
const worked = { ...shared, methods: [], marks_without_working: null };

async function show(answer: Answer, part: string | null = null) {
  const task: Task = {
    id: "t",
    title: "Title",
    subject: "Physics",
    level: "Higher", source: null,
    blocks: [{ type: "text", text: "Why?", marks: 2, part }],
  };
  vi.stubGlobal("fetch", () => Promise.resolve(Response.json({ answers: [answer] })));
  const { container } = render(<Answers task={task} />);
  fireEvent.click(screen.getByRole("button", { name: "Show answers" }));
  await screen.findByRole("article");
  return container;
}

test("shows every marking instruction of an answer", async () => {
  const container = await show(
    {
      ...worked,
      type: "number",
      part: "b-ii",
      accepted: [
        { value: 330000, tolerance: 0, unit: "J" },
        { value: 0.16, tolerance: 0.01, unit: null },
      ],
      unit_required: true,
      methods: [
        {
          name: "Formula",
          marks: [
            { reason: "Substitutes", example: "$E = Pt$" },
            { reason: "Calculates", example: null },
          ],
        },
      ],
      marks_without_working: 0,
      expected: [{ type: "text", text: "A model.", marks: null, part: null }],
      not_accepted: ["Too vague"],
      cancelling: ["Contradiction"],
      common_responses: [
        { response: "Forgot a step", marks: 1, awarded: ["lost", "followed_through"] },
      ],
      marking_notes: ["A note"],
    },
    "b-ii",
  );

  expect(screen.getByRole("heading", { level: 2 }).textContent).toBe("Answer to (b)(ii) 2 marks");
  for (const text of [
    "330\u00a0000 J",
    "0.16 ± 0.01",
    "The unit is needed.",
    "What each mark is for: Formula",
    "A model.",
    "Too vague",
    "Contradiction",
    "Mark 1 lost, Mark 2 earned by following through",
    "A note",
  ]) {
    expect(container.textContent).toContain(text);
  }
  expect(container.textContent).toContain("Right answer without working: 0 marks");
  expect(container.querySelector(".example .katex")).toBeTruthy();
});

test.each([
  [6.63e-34, "6.63 \\times 10^{-34}"],
  [-1.6e-19, "-1.6 \\times 10^{-19}"],
  [6.02e23, "6.02 \\times 10^{23}"],
])("shows %s in scientific notation", async (value, latex) => {
  const accepted = [{ value, tolerance: 0, unit: "J s" }];
  const container = await show({ ...worked, type: "number", accepted, unit_required: false });

  expect(container.querySelector(".right-answer annotation")?.textContent).toBe(latex);
  expect(container.querySelector(".right-answer")?.textContent).toMatch(/ J s$/);
});

test.each([
  [0, "0"],
  [0.0001, "0.0001"],
  [-2.5, "-2.5"],
  [3000000000, "3\u00a0000\u00a0000\u00a0000"],
])("shows %s in full", async (value, text) => {
  const accepted = [{ value, tolerance: 0, unit: null }];
  const container = await show({ ...worked, type: "number", accepted, unit_required: false });

  expect(container.querySelector(".right-answer")?.textContent).toBe(text);
});

test("shows points with their references and marks", async () => {
  const container = await show({
    ...shared,
    type: "points",
    points: [
      { accepted: ["It is fun", "It is lively"], marks: 1, references: ["play"], reference_marks: 1 },
    ],
  });

  expect(container.querySelector("li")?.textContent).toBe(
    "play (1 mark): It is fun / It is lively (1 mark)",
  );
});

test("numbers the methods when there are several", async () => {
  const marks = [{ reason: "Because", example: null }];
  await show({
    ...worked,
    type: "text",
    accepted: ["Yes"],
    methods: [{ name: null, marks }, { name: "Other", marks }],
  });

  expect(screen.getByRole("heading", { name: "Method 1" })).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Method 2: Other" })).toBeTruthy();
});

test("says when it doesn't know an answer type, and still shows the notes", async () => {
  await show({ ...shared, type: "hologram", marking_notes: ["A note"] } as unknown as Answer);

  expect(screen.getByText(/can't be shown/)).toBeTruthy();
  expect(screen.getByText("A note")).toBeTruthy();
});
