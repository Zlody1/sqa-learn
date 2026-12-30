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

/** A task in the list, with its topics and the past paper it is from, if any. */
export interface TaskListItem extends TaskSummary {
  topics: string[];
  year: number | null;
  paper: string | null;
  question_number: string | null;
}

export interface Task extends TaskSummary {
  blocks: Block[];
  /** Where a past paper question is from, with its acknowledgement; null for others. */
  source: string | null;
}

export interface CommonResponse {
  response: string;
  marks: number;
  awarded: ("earned" | "followed_through" | "lost" | "missing")[];
}

export interface Method {
  name: string | null;
  marks: { reason: string; example: string | null }[];
}

export interface AcceptedNumber {
  value: number;
  tolerance: number;
  unit: string | null;
}

export interface Point {
  accepted: string[];
  marks: number;
  references: string[];
  reference_marks: number;
}

interface BaseAnswer {
  part: string | null;
  expected: ContentBlock[];
  not_accepted: string[];
  cancelling: string[];
  common_responses: CommonResponse[];
  marking_notes: string[];
}

interface WorkedAnswer extends BaseAnswer {
  methods: Method[];
  /** All the marks when null. */
  marks_without_working: number | null;
}

export type Answer =
  | (WorkedAnswer & { type: "number"; accepted: AcceptedNumber[]; unit_required: boolean })
  | (WorkedAnswer & { type: "text"; accepted: string[] })
  | (BaseAnswer & { type: "points"; points: Point[] })
  | (BaseAnswer & { type: "choice"; correct: string[] });
