import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { App } from "./App";
import type { TaskListItem } from "./tasks";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
});

function item(id: string, changes: Partial<TaskListItem> = {}): TaskListItem {
  return {
    id,
    title: `Title of ${id}`,
    subject: "Physics",
    level: "National 5",
    topics: [],
    year: 2025,
    paper: "Paper 1",
    question_number: null,
    ...changes,
  };
}

async function open(address: string, tasks: TaskListItem[] | null) {
  window.history.replaceState(null, "", address);
  const reply = tasks ? Response.json(tasks) : new Response(null, { status: 500 });
  vi.stubGlobal("fetch", () => Promise.resolve(reply));
  render(<App />);
  await vi.waitFor(() => expect(screen.queryByText("Loading…")).toBeNull());
}

const hrefs = (parent: HTMLElement) =>
  within(parent)
    .getAllByRole("link")
    .map((link) => link.getAttribute("href"));

test("lists every subject once, in order, with what it has", async () => {
  const paper = { year: 2025, paper: "Paper 1" };
  await open("/", [
    item("a", paper),
    item("b", paper),
    item("c", { subject: "Computing Science", year: null, paper: null }),
  ]);

  expect(hrefs(screen.getByRole("main"))).toEqual([
    "/subjects/computing-science",
    "/subjects/physics",
  ]);
  expect(screen.getByText("1 past paper, 2 questions")).toBeTruthy();
  expect(screen.getByText("No past papers yet")).toBeTruthy();
});

test("counts papers of different levels separately, without a level choice", async () => {
  const paper = { year: 2025, paper: "Paper 1" };
  await open("/", [item("a", paper), item("b", { ...paper, level: "Higher" })]);

  expect(screen.getByText("2 past papers, 2 questions")).toBeTruthy();
  expect(screen.queryByRole("navigation", { name: "Level" })).toBeNull();
});

const currentLevel = () =>
  within(screen.getByRole("navigation", { name: "Level" })).getByRole("link", { current: true })
    .textContent;

test("a subject opens at National 5, or at a level that has something", async () => {
  await open("/subjects/physics", [item("a"), item("b", { level: "National 4" })]);
  expect(currentLevel()).toBe("National 5");
  cleanup();

  await open("/subjects/physics", [item("a", { level: "Higher" }), item("b", { subject: "Art" })]);
  expect(currentLevel()).toBe("Higher");
});

test("offers other levels only when there are tasks for them", async () => {
  await open("/subjects/physics", [item("a", { level: "Advanced Higher" })]);

  expect(hrefs(screen.getByRole("navigation", { name: "Level" }))).toEqual([
    "/subjects/physics?level=national-4",
    "/subjects/physics?level=national-5",
    "/subjects/physics?level=higher",
    "/subjects/physics?level=advanced-higher",
  ]);
});

test("lists a subject's papers newest first, with questions in number order", async () => {
  await open("/subjects/physics", [
    item("old", { year: 2024, paper: "Paper 1", question_number: "1" }),
    item("p2", { year: 2025, paper: "Paper 2", question_number: "1" }),
    item("ten", { year: 2025, paper: "Paper 1", question_number: "10" }),
    item("two", { year: 2025, paper: "Paper 1", question_number: "2" }),
    item("own", { year: null, paper: null, topics: ["Hidden"] }),
    item("else", { subject: "Art", year: 2025 }),
  ]);

  const papers = screen.getByRole("region", { name: "Past papers" });
  const names = [...papers.querySelectorAll("summary .name")].map((name) => name.textContent);
  expect(names).toEqual(["2025 Paper 1", "2025 Paper 2", "2024 Paper 1"]);
  const links = [...papers.querySelectorAll("a")].map((link) => link.getAttribute("href"));
  expect(links).toEqual(["/tasks/two", "/tasks/ten", "/tasks/p2", "/tasks/old"]);
  expect(document.querySelector('a[href="/tasks/own"]')).toBeNull();
  expect(screen.queryByRole("button", { name: "Hidden" })).toBeNull();
});

test("shows only the chosen level of a subject", async () => {
  await open("/subjects/physics?level=national-4", [item("a", { year: 2025 })]);

  expect(screen.getByText(/no past papers at National 4 yet/)).toBeTruthy();
  expect(screen.queryByText("2025")).toBeNull();
});

const topical = [
  item("a", { topics: ["Waves"], year: 2025, paper: "Paper 1" }),
  item("b", { topics: ["Waves", "Heat"] }),
  item("c", { topics: ["Electric fields"] }),
  item("d", { topics: ["Microwaves"] }),
  item("e", { topics: ["Space"], level: "Higher" }),
];
const matching = () =>
  within(screen.getByRole("listbox", { name: "Matching topics" }))
    .getAllByRole("option")
    .map((option) => option.textContent);
const allTopics = () =>
  within(screen.getByRole("region", { name: "All topics" })).getAllByRole("button");
const chosenTopics = () =>
  allTopics()
    .filter((button) => button.getAttribute("aria-pressed") === "true")
    .map((button) => button.textContent);
const questions = () =>
  [...document.querySelectorAll(".paper a")].map((link) => link.getAttribute("href"));
const box = () => screen.getByRole<HTMLInputElement>("combobox", { name: "Topic" });

test("lists all the level's topics below the box, and matching ones while typing", async () => {
  await open("/subjects/physics", topical);
  const all = ["Electric fields", "Heat", "Microwaves", "Waves"];
  expect(allTopics().map((button) => button.textContent)).toEqual(all);
  expect(chosenTopics()).toEqual([]);
  expect(questions()).toHaveLength(4);

  fireEvent.click(box());
  fireEvent.keyDown(box(), { key: "ArrowDown" });
  expect(screen.queryByRole("listbox")).toBeNull();

  fireEvent.change(box(), { target: { value: "WAV" } });
  expect(matching()).toEqual(["Waves", "Microwaves"]);
  expect(allTopics()).toHaveLength(4);
  expect(questions()).toEqual(["/tasks/a", "/tasks/b", "/tasks/d"]);
  expect(screen.getByRole("status").textContent).toBe("3 questions found");
  expect(document.querySelector("details")?.open).toBe(true);

  fireEvent.click(screen.getByRole("button", { name: "Clear" }));
  expect(screen.queryByRole("listbox")).toBeNull();
  expect(document.querySelector("details")?.open).toBe(false);
});

test("every topic is listed, however many there are", async () => {
  const topics = Array.from({ length: 40 }, (_, index) => `Topic ${index}`);
  await open("/subjects/physics", [item("a", { topics })]);

  expect(allTopics()).toHaveLength(40);
});

test("a topic from the list is chosen, and chosen again to show everything", async () => {
  await open("/subjects/physics?level=national-5", topical);
  const waves = screen.getByRole("button", { name: "Waves" });

  fireEvent.click(waves);
  expect(box().value).toBe("Waves");
  expect(chosenTopics()).toEqual(["Waves"]);
  expect(questions()).toEqual(["/tasks/a", "/tasks/b"]);
  expect(window.location.search).toBe("?level=national-5&topic=Waves");
  expect(screen.queryByRole("listbox")).toBeNull();

  fireEvent.click(waves);
  expect(box().value).toBe("");
  expect(chosenTopics()).toEqual([]);
  expect(questions()).toHaveLength(4);
  expect(window.location.search).toBe("?level=national-5");
});

test("choosing a matching topic shows only its questions and keeps it in the address", async () => {
  await open("/subjects/physics?level=national-5", topical);

  fireEvent.change(box(), { target: { value: "wav" } });
  fireEvent.click(screen.getByRole("option", { name: "Waves" }));

  expect(screen.queryByRole("listbox")).toBeNull();
  expect(box().value).toBe("Waves");
  expect(questions()).toEqual(["/tasks/a", "/tasks/b"]);
  expect(window.location.search).toBe("?level=national-5&topic=Waves");
  cleanup();

  await open("/subjects/physics?topic=Heat", topical);
  expect(box().value).toBe("Heat");
  expect(chosenTopics()).toEqual(["Heat"]);
  expect(questions()).toEqual(["/tasks/b"]);
});

test("a topic typed in full comes before longer ones", async () => {
  const sector = { topics: ["Area of a sector"] };
  await open("/subjects/physics", [item("a", sector), item("b", sector), item("c", { topics: ["Area"] })]);

  fireEvent.change(box(), { target: { value: "area" } });
  expect(matching()).toEqual(["Area", "Area of a sector"]);
  fireEvent.keyDown(box(), { key: "Enter" });
  expect(questions()).toEqual(["/tasks/c"]);
});

test("the dropdown works with the arrow keys and Escape", async () => {
  await open("/subjects/physics", topical);
  // jsdom has no layout, so it lacks this.
  Element.prototype.scrollIntoView = vi.fn();
  const press = (key: string) => fireEvent.keyDown(box(), { key });
  const active = () => screen.queryByRole("option", { selected: true })?.textContent;

  // Matches "Electric fields", "Waves", "Heat" and "Microwaves", in this order.
  fireEvent.change(box(), { target: { value: "e" } });
  press("ArrowDown");
  press("ArrowDown");
  expect(active()).toBe("Waves");
  expect(box().getAttribute("aria-activedescendant")).toBe("topic-1");
  press("ArrowUp");
  press("ArrowUp");
  expect(active()).toBe("Microwaves");
  press("Escape");
  expect(screen.queryByRole("listbox")).toBeNull();
  expect(box().value).toBe("e");

  press("ArrowDown");
  press("ArrowDown");
  press("Enter");
  expect(box().value).toBe("Electric fields");

  fireEvent.click(box());
  fireEvent.blur(box());
  expect(screen.queryByRole("listbox")).toBeNull();
});

test("Enter chooses the first match, and no match is explained", async () => {
  await open("/subjects/physics", topical);

  fireEvent.change(box(), { target: { value: "fiel" } });
  fireEvent.keyDown(box(), { key: "Enter" });
  expect(box().value).toBe("Electric fields");

  fireEvent.change(box(), { target: { value: "poetry" } });
  expect(screen.getByRole("status").textContent).toBe("No topic matches “poetry”.");
  expect(questions()).toEqual([]);
});

test("says when a subject doesn't exist, and when there are none", async () => {
  await open("/subjects/magic", [item("a")]);
  expect(screen.getByRole("alert").textContent).toMatch(/no such subject/);
  cleanup();

  await open("/", []);
  expect(screen.getByText("There are no subjects yet.")).toBeTruthy();
});

test("shows an error when the subjects fail to load", async () => {
  await open("/", null);

  expect(screen.getByRole("alert").textContent).toMatch(/could not be loaded/);
});
