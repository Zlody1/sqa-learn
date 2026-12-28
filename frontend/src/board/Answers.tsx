import { useState, type ReactNode } from "react";

import { getAnswers } from "../api";
import type { AcceptedNumber, Answer, CommonResponse, Method, Point, Task } from "../tasks";
import { useLoaded } from "../useLoaded";
import { BlockView } from "./Board";
import { InlineText, Latex } from "./Latex";

const AWARDED = {
  earned: "earned",
  followed_through: "earned by following through",
  lost: "lost",
  missing: "missing",
};

/** Answers are only asked for when the learner wants to see them. */
export function Answers({ task }: { task: Task }) {
  const [shown, setShown] = useState(false);
  const [attempt, setAttempt] = useState(0);

  return (
    <section className="answers" aria-label="Answers">
      <button type="button" aria-expanded={shown} onClick={() => setShown(!shown)}>
        {shown ? "Hide answers" : "Show answers"}
      </button>
      {shown && (
        <LoadedAnswers key={attempt} task={task} onRetry={() => setAttempt(attempt + 1)} />
      )}
    </section>
  );
}

function LoadedAnswers({ task, onRetry }: { task: Task; onRetry: () => void }) {
  const answers = useLoaded(() => getAnswers(task.id));

  if (answers.kind === "loading") return <p role="status">Loading the answers…</p>;
  if (answers.kind === "error") {
    return (
      <div role="alert">
        <p>The answers could not be loaded.</p>
        <button type="button" onClick={onRetry}>
          Try again
        </button>
      </div>
    );
  }
  return answers.value.map((answer, index) => (
    <AnswerView key={index} task={task} answer={answer} />
  ));
}

function AnswerView({ task, answer }: { task: Task; answer: Answer }) {
  const question = task.blocks.find(
    (block) => block.type === "text" && block.marks !== null && block.part === answer.part,
  );
  const marks = question?.type === "text" ? question.marks : null;

  return (
    <article className="answer">
      <h2>
        {answer.part === null ? "Answer" : `Answer to ${partName(answer.part)}`}
        {marks !== null && <span className="marks"> {count(marks)}</span>}
      </h2>
      <RightAnswer answer={answer} />
      {answer.expected.length > 0 && (
        <Section title="Model answer">
          {answer.expected.map((block, index) => (
            <BlockView key={index} taskId={task.id} block={block} />
          ))}
        </Section>
      )}
      {"methods" in answer && <Methods methods={answer.methods} />}
      {"marks_without_working" in answer && answer.marks_without_working !== null && (
        <p>
          <strong>Right answer without working:</strong> {count(answer.marks_without_working)}
        </p>
      )}
      <Notes title="Not accepted" notes={answer.not_accepted} />
      <Notes title="Loses the marks, even next to a right answer" notes={answer.cancelling} />
      <CommonResponses responses={answer.common_responses} />
      <Notes title="Notes" notes={answer.marking_notes} />
    </article>
  );
}

function RightAnswer({ answer }: { answer: Answer }) {
  switch (answer.type) {
    case "number":
      return (
        <>
          <AnyOf>
            {answer.accepted.map((number, index) => (
              <AcceptedValue key={index} number={number} />
            ))}
          </AnyOf>
          {answer.unit_required && <p>The unit is needed.</p>}
        </>
      );
    case "text":
      return <AnyOf>{answer.accepted.map(inline)}</AnyOf>;
    case "choice":
      return <p className="right-answer">{answer.correct.join(" and ")}</p>;
    case "points":
      return (
        <Section title="Any of these points, up to all the marks">
          <ul>
            {answer.points.map((point, index) => (
              <li key={index}>
                <PointView point={point} />
              </li>
            ))}
          </ul>
        </Section>
      );
    default:
      // Never reached by the types above, so forgetting one is a type error.
      return <UnknownAnswer answer={answer satisfies never} />;
  }
}

/** Shown when this page is older than the task; the shared fields still follow. */
function UnknownAnswer({ answer }: { answer: object }) {
  return (
    <p className="missing-block" data-type={"type" in answer ? String(answer.type) : undefined}>
      This answer can't be shown. Reload the page to get the latest version.
    </p>
  );
}

function AnyOf({ children }: { children: ReactNode[] }) {
  if (children.length === 0) return null;
  if (children.length === 1) return <p className="right-answer">{children}</p>;
  return (
    <Section title="Any of these">
      <ul className="right-answer">
        {children.map((child, index) => (
          <li key={index}>{child}</li>
        ))}
      </ul>
    </Section>
  );
}

function PointView({ point }: { point: Point }) {
  return (
    <>
      {point.references.length > 0 && (
        <>
          {separated(point.references)}
          {point.reference_marks > 0 && ` (${count(point.reference_marks)})`}
          {": "}
        </>
      )}
      {separated(point.accepted)} ({count(point.marks)})
    </>
  );
}

function Methods({ methods }: { methods: Method[] }) {
  return methods.map((method, index) => (
    <Section key={index} title={methodTitle(method, index, methods.length)}>
      <ol>
        {method.marks.map((mark, position) => (
          <li key={position}>
            <InlineText text={mark.reason} />
            {mark.example !== null && (
              <div className="example">
                <InlineText text={mark.example} />
              </div>
            )}
          </li>
        ))}
      </ol>
    </Section>
  ));
}

function CommonResponses({ responses }: { responses: CommonResponse[] }) {
  if (responses.length === 0) return null;
  return (
    <Section title="Common responses">
      <ul>
        {responses.map((common, index) => (
          <li key={index}>
            <InlineText text={common.response} /> <strong>{count(common.marks)}</strong>
            {common.awarded.length > 1 && (
              <div className="example">
                {common.awarded
                  .map((result, mark) => `Mark ${mark + 1} ${AWARDED[result]}`)
                  .join(", ")}
              </div>
            )}
          </li>
        ))}
      </ul>
    </Section>
  );
}

function Notes({ title, notes }: { title: string; notes: string[] }) {
  if (notes.length === 0) return null;
  return (
    <Section title={title}>
      <ul>
        {notes.map((note, index) => (
          <li key={index}>
            <InlineText text={note} />
          </li>
        ))}
      </ul>
    </Section>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <>
      <h3>{title}</h3>
      {children}
    </>
  );
}

function inline(text: string, index: number) {
  return <InlineText key={index} text={text} />;
}

function separated(texts: string[]) {
  return texts.map((text, index) => (
    <span key={index}>
      {index > 0 && " / "}
      <InlineText text={text} />
    </span>
  ));
}

function count(marks: number): string {
  return `${marks} ${marks === 1 ? "mark" : "marks"}`;
}

/** "b-ii" is shown as "(b)(ii)", as papers do. */
function partName(part: string): string {
  return part
    .split("-")
    .map((name) => `(${name})`)
    .join("");
}

function methodTitle(method: Method, index: number, total: number): string {
  const title = total === 1 ? "What each mark is for" : `Method ${index + 1}`;
  return method.name === null ? title : `${title}: ${method.name}`;
}

function AcceptedValue({ number }: { number: AcceptedNumber }) {
  return (
    <>
      <Value value={number.value} />
      {number.tolerance > 0 && (
        <>
          {" ± "}
          <Value value={number.tolerance} />
        </>
      )}
      {number.unit !== null && ` ${number.unit}`}
    </>
  );
}

/** Very large and very small numbers are in scientific notation, with all their digits. */
function Value({ value }: { value: number }) {
  const size = Math.abs(value);
  if (size !== 0 && (size < 1e-4 || size >= 1e10)) {
    const [digits, exponent] = value.toExponential().split("e");
    return <Latex latex={`${digits} \\times 10^{${Number(exponent)}}`} />;
  }
  return value.toLocaleString("en-GB", { maximumFractionDigits: 20 }).replaceAll(",", "\u00a0");
}
