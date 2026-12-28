import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { App } from "./App";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
});

const summary = { id: "a-task", title: "A task", subject: "Physics", level: "Higher" };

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
  stubApi({ "/api/echo": new Response(null, { status: 502 }) });
  render(<App />);

  send("hello");

  expect(await screen.findByText(/Could not reach the API/)).toBeTruthy();
});

test("links to each task grouped by subject", async () => {
  const second = {
    id: "other-task",
    title: "Other task",
    subject: "Mathematics",
    level: "National 5",
  };
  stubApi({ "/api/tasks": Response.json([summary, second]) });
  render(<App />);

  const link = await screen.findByRole("link", { name: /A task/ });
  expect(link.getAttribute("href")).toBe("/tasks/a-task");
  expect(screen.getByRole("link", { name: /Other task/ }).getAttribute("href")).toBe(
    "/tasks/other-task",
  );
  expect(screen.getByRole("heading", { name: "Physics" })).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Mathematics" })).toBeTruthy();
});

test("shows the task from the address", async () => {
  window.history.replaceState(null, "", "/tasks/a-task");
  const task = { ...summary, blocks: [{ type: "text", text: "Read this.", marks: null, part: null }] };
  stubApi({ "/api/tasks/a-task": Response.json(task) });
  render(<App />);

  expect(await screen.findByRole("heading", { name: "A task" })).toBeTruthy();
  expect(screen.getByRole("link", { name: "All tasks" }).getAttribute("href")).toBe("/");
  expect(screen.getByText("Read this.")).toBeTruthy();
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

test("says when there are no tasks", async () => {
  stubApi({ "/api/tasks": Response.json([]) });
  render(<App />);

  expect(await screen.findByText("There are no tasks yet.")).toBeTruthy();
});

test("shows an error when the task list fails to load", async () => {
  stubApi({});
  render(<App />);

  expect(await screen.findByText(/Tasks could not be loaded/)).toBeTruthy();
});

test("shows an error for an unknown task", async () => {
  window.history.replaceState(null, "", "/tasks/missing");
  stubApi({});
  render(<App />);

  expect((await screen.findByRole("alert")).textContent).toMatch(/could not be loaded/);
});
