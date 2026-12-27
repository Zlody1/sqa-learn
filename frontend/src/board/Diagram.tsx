import { useId } from "react";

import type { DiagramBlock, Shape } from "../tasks";
import { InlineText } from "./Latex";

export const KNOWN_SHAPES: ReadonlySet<string> = new Set<Shape["type"]>([
  "point",
  "line",
  "polygon",
  "circle",
  "arc",
  "label",
]);

/**
 * Shapes are SVG and scale with the board. Labels are HTML placed over it, so their text stays
 * the same size on every screen. Task coordinates have y pointing up; SVG has it pointing down.
 */
export function Diagram({ block }: { block: DiagramBlock }) {
  const { width, height, shapes } = block;
  const arrowId = `arrow-${useId()}`;
  const hasArrow = shapes.some((shape) => shape.type === "line" && shape.arrow);

  return (
    <div className="diagram" role="img" aria-label={block.description}>
      <div
        className="diagram-canvas"
        // The width limit keeps tall diagrams from filling more than a screen.
        style={{ aspectRatio: `${width} / ${height}`, maxWidth: `${(24 * width) / height}rem` }}
      >
        <svg viewBox={`0 0 ${width} ${height}`}>
          {hasArrow && (
            <defs>
              <marker
                id={arrowId}
                className="arrow-marker"
                viewBox="0 0 10 10"
                refX="8.5"
                refY="5"
                markerWidth="5"
                markerHeight="5"
                orient="auto"
              >
                <path d="M 0 1.2 L 9 5 L 0 8.8 Z" />
              </marker>
            </defs>
          )}
          {shapes.map((shape, index) => (
            <Drawing key={index} shape={shape} height={height} arrowId={arrowId} />
          ))}
        </svg>
        {shapes.map(
          (shape, index) =>
            shape.type === "label" && (
              <span
                key={index}
                className={`label label-${shape.placement}`}
                style={{
                  left: `${(shape.at[0] / width) * 100}%`,
                  top: `${(1 - shape.at[1] / height) * 100}%`,
                }}
              >
                <InlineText text={shape.text} />
              </span>
            ),
        )}
      </div>
    </div>
  );
}

function arcPath(
  centre: [number, number],
  radius: number,
  startAngle: number,
  endAngle: number,
  height: number,
): string {
  const [cx, cy] = centre;
  const startRad = (startAngle * Math.PI) / 180;
  const endRad = (endAngle * Math.PI) / 180;
  const sx = cx + radius * Math.cos(startRad);
  const sy = height - (cy + radius * Math.sin(startRad));
  const ex = cx + radius * Math.cos(endRad);
  const ey = height - (cy + radius * Math.sin(endRad));
  const sweep = (((endAngle - startAngle) % 360) + 360) % 360;
  const largeArc = sweep > 180 ? 1 : 0;
  // Sweep flag 0 draws counterclockwise in SVG's y-down coordinates, matching y-up math angles.
  return `M${fmt(sx)} ${fmt(sy)} A${fmt(radius)} ${fmt(radius)} 0 ${largeArc} 0 ${fmt(ex)} ${fmt(ey)}`;
}

function fmt(value: number): string {
  return Number(value.toFixed(4)).toString();
}

function Drawing({
  shape,
  height,
  arrowId,
}: {
  shape: Shape;
  height: number;
  arrowId: string;
}) {
  switch (shape.type) {
    case "point": {
      const [x, y] = shape.at;
      // A line without length and with round ends is a dot that doesn't scale.
      return <path className="point" d={`M${x} ${height - y}h0`} />;
    }
    case "line":
      return (
        <line
          className={shape.dashed ? "dashed" : undefined}
          markerEnd={shape.arrow ? `url(#${arrowId})` : undefined}
          x1={shape.start[0]}
          y1={height - shape.start[1]}
          x2={shape.end[0]}
          y2={height - shape.end[1]}
        />
      );
    case "polygon":
      return <polygon points={shape.points.map(([x, y]) => `${x},${height - y}`).join(" ")} />;
    case "circle":
      return <circle cx={shape.centre[0]} cy={height - shape.centre[1]} r={shape.radius} />;
    case "arc":
      return (
        <path
          className="arc"
          d={arcPath(shape.centre, shape.radius, shape.start_angle, shape.end_angle, height)}
        />
      );
    case "label":
      return null;
  }
}
