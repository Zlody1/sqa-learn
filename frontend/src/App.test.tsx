import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { App } from "./App";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function send(message: string) {
  fireEvent.change(screen.getByLabelText("Send a message to the API"), {
    target: { value: message },
  });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));
}

test("shows the API reply", async () => {
  const fetchMock = vi.fn().mockResolvedValue(Response.json({ message: "hello" }));
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);

  send("hello");

  expect(await screen.findByText("API replied: hello")).toBeTruthy();
  expect(fetchMock).toHaveBeenCalledWith(
    "/api/echo",
    expect.objectContaining({ method: "POST", body: '{"message":"hello"}' }),
  );
});

test("shows an error when the API fails", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 502 })));
  render(<App />);

  send("hello");

  expect(await screen.findByText(/Could not reach the API/)).toBeTruthy();
});
