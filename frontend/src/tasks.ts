// What the API sends of the task format, which the backend defines in `app/tasks.py`.
// A newer backend can send block and shape types that aren't listed here.

export type Position = [x: number, y: number];

export type Shape =
  | { type: "point"; at: Position }
  | { type: "line"; start: Position; end: Position; dashed: boolean; arrow: boolean }
  | { type: "polygon"; points: Position[] }
  | { type: "circle"; centre: Position; radius: number }
  | { type: "arc"; centre: Position; radius: number; start_angle: number; end_angle: number }
  | {
      type: "label";
      at: Position;
      text: string;
      placement: "centre" | "above" | "below" | "left" | "right";
    };

export interface TextBlock {
  type: "text";
  text: string;
  marks: number | null;
  part: string | null;
}

export interface FormulaBlock {
  type: "formula";
  latex: string;
}

export interface DiagramBlock {
  type: "diagram";
  description: string;
  width: number;
  height: number;
  shapes: Shape[];
}

export interface ImageBlock {
  type: "image";
  path: string;
  description: string;
  width: number;
  height: number;
}

export type ContentBlock = TextBlock | FormulaBlock | DiagramBlock | ImageBlock;

/** Multiple choice options, lettered A, B, C... in order. */
export interface ChoiceBlock {
  type: "choice";
  part: string | null;
  options: { blocks: ContentBlock[] }[];
}

export type Block = ContentBlock | ChoiceBlock;

export interface TaskSummary {
  id: string;
  title: string;
  subject: string;
  level: string;
}

export interface Task extends TaskSummary {
  blocks: Block[];
}
