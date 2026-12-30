import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import type { Block } from "../tasks";
import { Board } from "./Board";

afterEach(cleanup);

function show(...blocks: Block[]) {
  const task = { id: "t", title: "Title", subject: "Physics", level: "Higher", source: null, blocks };
  return render(<Board task={task} />).container;
}

test("shows text with inline formulas, literal dollars and marks", () => {
  const container = show(
    { type: "text", text: "Solve $x^2$ for \\$5 <b>now</b>.", marks: 1, part: null },
    { type: "text", text: "Explain.", marks: 3, part: null },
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
    { type: "text", text: "Broken $\\nope$ inline.", marks: null, part: null },
    { type: "text", text: "Still here.", marks: null, part: null },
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
  expect(image.getAttribute("src")).toBe("/api/tasks/t/media/map.png");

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

test("shows multiple choice options as a lettered list, with any content", () => {
  const container = show({
    type: "choice",
    part: null,
    options: [
      { blocks: [{ type: "text", text: "About $5$ N", marks: null, part: null }] },
      { blocks: [{ type: "image", path: "b.png", description: "A graph", width: 8, height: 6 }] },
    ],
  });

  expect(container.querySelectorAll("ol.choice > li")).toHaveLength(2);
  expect(container.querySelector("li .katex")).toBeTruthy();
  const image = screen.getByRole("img", { name: "A graph" });
  expect(image.getAttribute("src")).toBe("/api/tasks/t/media/b.png");
});

test("shows a fallback for a block type it doesn't know, and the rest of the task", () => {
  show(
    { type: "audio", path: "bird.mp3", description: "A bird singing" } as unknown as Block,
    { type: "hologram" } as unknown as Block,
    { type: "text", text: "Still here.", marks: null, part: null },
  );

  expect(screen.getAllByText(/can't be shown/)).toHaveLength(2);
  expect(screen.getByText("It shows: A bird singing")).toBeTruthy();
  expect(screen.getByText("Still here.")).toBeTruthy();
});

test("describes a diagram that has a shape it doesn't know", () => {
  show({
    type: "diagram",
    description: "A star",
    width: 10,
    height: 5,
    shapes: [{ type: "star", at: [1, 1] }],
  } as unknown as Block);

  expect(screen.queryByRole("img")).toBeNull();
  expect(screen.getByText("It shows: A star")).toBeTruthy();
});
