import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import type { Block, Task } from "../tasks";
import { Board } from "./Board";

afterEach(cleanup);

function show(...blocks: Block[]) {
  const task = { id: "t", title: "Title", subject: "Physics", level: "Higher", blocks };
  return render(<Board task={task} />).container;
}

test("shows text with inline formulas, literal dollars and marks", () => {
  const container = show(
    { type: "text", text: "Solve $x^2$ for \\$5 <b>now</b>.", marks: 1 },
    { type: "text", text: "Explain.", marks: 3 },
  );

  expect(container.querySelectorAll(".text-block .katex")).toHaveLength(1);
  expect(container.querySelector(".text-block")?.textContent).toContain("for $5 <b>now</b>.");
  expect(screen.getByText("1 mark")).toBeTruthy();
  expect(screen.getByText("3 marks")).toBeTruthy();
});

test("shows a formula with MathML for screen readers", () => {
  show({ type: "formula", latex: "\\frac{1}{2}" });

  expect(screen.getByRole("group", { name: "Formula" }).querySelector("math mfrac")).toBeTruthy();
});

test("shows the source of a broken formula and the rest of the task", () => {
  show(
    { type: "formula", latex: "\\frac{1}{" },
    { type: "text", text: "Broken $\\nope$ inline.", marks: null },
    { type: "text", text: "Still here.", marks: null },
  );

  expect(screen.getByText("\\frac{1}{")).toBeTruthy();
  expect(screen.getByText("\\nope")).toBeTruthy();
  expect(screen.getByText("Still here.")).toBeTruthy();
});

test("draws a described diagram with y pointing up", () => {
  show({
    type: "diagram",
    description: "Some shapes",
    width: 10,
    height: 5,
    shapes: [
      { type: "point", at: [1, 1] },
      { type: "line", start: [0, 0], end: [10, 5], dashed: true, arrow: true },
      { type: "polygon", points: [[0, 0], [10, 0], [0, 5]] },
      { type: "circle", centre: [5, 2], radius: 2 },
      { type: "arc", centre: [5, 0], radius: 4, start_angle: 0, end_angle: 180 },
      { type: "arc", centre: [5, 2.5], radius: 2, start_angle: 0, end_angle: 270 },
      { type: "label", at: [5, 4], text: "$A$", placement: "above" },
    ],
  });

  const diagram = screen.getByRole("img", { name: "Some shapes" });
  expect(diagram.querySelector(".point")?.getAttribute("d")).toBe("M1 4h0");
  const line = diagram.querySelector("line.dashed");
  expect(line?.getAttribute("y1")).toBe("5");
  expect(line?.getAttribute("marker-end")).toMatch(/^url\(#arrow-.+\)$/);
  expect(diagram.querySelector("marker path")).toBeTruthy();
  expect(diagram.querySelector("polygon")?.getAttribute("points")).toBe("0,5 10,5 0,0");
  expect(diagram.querySelector("circle")?.getAttribute("cy")).toBe("3");
  const arcs = diagram.querySelectorAll("path.arc");
  expect(arcs).toHaveLength(2);
  expect(arcs[0]?.getAttribute("d")).toBe("M9 5 A4 4 0 0 0 1 5");
  expect(arcs[1]?.getAttribute("d")).toBe("M7 2.5 A2 2 0 1 0 5 4.5");
  const label = diagram.querySelector<HTMLElement>(".label-above");
  expect([label?.style.left, label?.style.top]).toEqual(["50%", "20%"]);
  expect(label?.querySelector(".katex")).toBeTruthy();
});

test("shows an image, and its description when it fails to load", () => {
  show({ type: "image", path: "map.png", description: "A map", width: 80, height: 60 });

  const image = screen.getByRole("img", { name: "A map" });
  expect(image.getAttribute("src")).toBe("/task-images/map.png");

  fireEvent.error(image);

  expect(screen.queryByRole("img")).toBeNull();
  expect(screen.getByText("A map")).toBeTruthy();
});

test("uses unique arrow marker ids across diagrams", () => {
  const arrowDiagram: Block = {
    type: "diagram",
    description: "An arrow",
    width: 10,
    height: 5,
    shapes: [{ type: "line", start: [0, 0], end: [5, 5], dashed: false, arrow: true }],
  };
  const container = show(arrowDiagram, arrowDiagram);

  const markers = Array.from(container.querySelectorAll("marker"));
  expect(markers).toHaveLength(2);
  expect(new Set(markers.map((marker) => marker.id)).size).toBe(2);
});

const samples = import.meta.glob<Task>("../../../backend/app/sample_tasks/*.json", {
  eager: true,
  import: "default",
});

test("finds the sample tasks", () => {
  expect(Object.keys(samples)).toHaveLength(11);
});

test.each(Object.entries(samples))("renders %s cleanly without regressions", (_, sample) => {
  const { container } = render(<Board task={sample} />);

  expect(screen.getByRole("heading", { name: sample.title })).toBeTruthy();
  expect(container.querySelector(".broken-formula")).toBeNull();
  expect(container.querySelector(".broken-image")).toBeNull();

  for (const image of container.querySelectorAll("img")) {
    expect(image.getAttribute("src")).toMatch(/^\/task-images\//);
    expect(image.getAttribute("alt")?.trim()).toBeTruthy();
    expect(Number(image.getAttribute("width"))).toBeGreaterThan(0);
    expect(Number(image.getAttribute("height"))).toBeGreaterThan(0);
  }

  for (const diagram of container.querySelectorAll(".diagram")) {
    expect(diagram.getAttribute("aria-label")?.trim()).toBeTruthy();
    const svg = diagram.querySelector("svg");
    expect(svg?.getAttribute("viewBox")).toBeTruthy();
    for (const arc of diagram.querySelectorAll("path.arc")) {
      const d = arc.getAttribute("d") ?? "";
      expect(d).toMatch(/^M[\d.-]+ [\d.-]+ A[\d.-]+ [\d.-]+ 0 [01] 0 [\d.-]+ [\d.-]+$/);
    }
    for (const line of diagram.querySelectorAll("line[marker-end]")) {
      const match = /^url\(#(.+)\)$/.exec(line.getAttribute("marker-end") ?? "");
      expect(match?.[1]).toBeTruthy();
      expect(svg?.querySelector(`marker[id="${match?.[1]}"]`)).toBeTruthy();
    }
    for (const label of diagram.querySelectorAll<HTMLElement>(".label")) {
      const left = Number.parseFloat(label.style.left);
      const top = Number.parseFloat(label.style.top);
      expect(left).toBeGreaterThanOrEqual(0);
      expect(left).toBeLessThanOrEqual(100);
      expect(top).toBeGreaterThanOrEqual(0);
      expect(top).toBeLessThanOrEqual(100);
    }
  }
});
