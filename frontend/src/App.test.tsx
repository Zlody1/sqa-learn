import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { App } from "./App";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  window.history.replaceState(null, "", "/");
});

const summary = {
  id: "a-task",
  title: "A task",
  subject: "Physics",
  level: "Higher",
  topics: [],
  year: null,
  paper: null,
  question_number: null,
};

const choice = {
  type: "choice",
  part: null,
  correct: ["B", "C"],
  expected: [],
  not_accepted: [],
  cancelling: [],
  common_responses: [],
  marking_notes: [],
};

function stubApi(replies: Record<string, Response>) {
  const fetchMock = vi.fn((path: string) =>
    Promise.resolve(replies[path]?.clone() ?? new Response(null, { status: 404 })),
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function send(message: string) {
  fireEvent.change(screen.getByLabelText("Send a message to the API"), {
    target: { value: message },
  });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));
}

test("shows the API reply", async () => {
  window.history.replaceState(null, "", "/api-check");
  const fetchMock = stubApi({ "/api/echo": Response.json({ message: "hello" }) });
  render(<App />);

  send("hello");

  expect(await screen.findByText("API replied: hello")).toBeTruthy();
  expect(fetchMock).toHaveBeenCalledWith(
    "/api/echo",
    expect.objectContaining({ method: "POST", body: '{"message":"hello"}' }),
  );
});

test("shows an error when the API fails", async () => {
  window.history.replaceState(null, "", "/api-check");
  stubApi({ "/api/echo": new Response(null, { status: 502 }) });
  render(<App />);

  send("hello");

  expect(await screen.findByText(/Could not reach the API/)).toBeTruthy();
});

test("shows the task from the address", async () => {
  window.history.replaceState(null, "", "/tasks/a-task");
  const task = { ...summary, blocks: [{ type: "text", text: "Read this.", marks: null, part: null }] };
  stubApi({ "/api/tasks/a-task": Response.json(task) });
  render(<App />);

  expect(await screen.findByRole("heading", { name: "A task" })).toBeTruthy();
  expect(screen.getByRole("link", { name: "Subjects" }).getAttribute("href")).toBe("/");
  expect(screen.getByRole("link", { name: "Physics" }).getAttribute("href")).toBe(
    "/subjects/physics?level=higher",
  );
  expect(screen.getByText("Read this.")).toBeTruthy();
});

function comeFrom(referrer: string) {
  vi.spyOn(document, "referrer", "get").mockReturnValue(referrer);
}

test.each([
  ["", "/subjects/physics?level=higher"],
  ["https://example.com/subjects/physics", "/subjects/physics?level=higher"],
  [
    `${window.location.origin}/subjects/physics?topic=Waves`,
    `${window.location.origin}/subjects/physics?topic=Waves`,
  ],
])("Back after coming from '%s' leads to %s", async (referrer, target) => {
  comeFrom(referrer);
  window.history.replaceState(null, "", "/tasks/a-task");
  stubApi({ "/api/tasks/a-task": Response.json({ ...summary, blocks: [] }) });
  render(<App />);
  await screen.findByRole("heading", { name: "A task" });

  expect(screen.getByRole("link", { name: "Back" }).getAttribute("href")).toBe(target);
});

test("Back works for a task that can't be loaded", async () => {
  window.history.replaceState(null, "", "/tasks/missing");
  stubApi({});
  render(<App />);
  await screen.findByRole("alert");

  expect(screen.getByRole("link", { name: "Back" }).getAttribute("href")).toBe("/");
});

test("asks for the answers only when the learner does, and can try again", async () => {
  window.history.replaceState(null, "", "/tasks/a-task");
  const replies: Record<string, Response> = {
    "/api/tasks/a-task": Response.json({ ...summary, blocks: [] }),
  };
  const fetchMock = stubApi(replies);
  render(<App />);

  const button = await screen.findByRole("button", { name: "Show answers" });
  expect(fetchMock).toHaveBeenCalledTimes(1);

  fireEvent.click(button);
  expect((await screen.findByRole("alert")).textContent).toMatch(/could not be loaded/);

  replies["/api/tasks/a-task/answers"] = Response.json({ answers: [choice] });
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("B and C")).toBeTruthy();

  fireEvent.click(screen.getByRole("button", { name: "Hide answers" }));
  expect(screen.queryByText("B and C")).toBeNull();
});

test.each([
  ["Physics 2025. Copyright © Example.", 1],
  [null, 0],
])("shows the source '%s' without pressing anything", async (source, shown) => {
  window.history.replaceState(null, "", "/tasks/a-task");
  stubApi({ "/api/tasks/a-task": Response.json({ ...summary, blocks: [], source }) });
  render(<App />);
  await screen.findByRole("heading", { name: "A task" });

  expect(screen.queryAllByText(/^Source: /)).toHaveLength(shown);
  if (source) expect(screen.getByText(`Source: ${source}`)).toBeTruthy();
});

test("shows an error for an unknown task", async () => {
  window.history.replaceState(null, "", "/tasks/missing");
  stubApi({});
  render(<App />);

  expect((await screen.findByRole("alert")).textContent).toMatch(/could not be loaded/);
});
