import { useState } from "react";

import type { Block, ImageBlock, Task } from "../tasks";
import "./board.css";
import { Diagram, KNOWN_SHAPES } from "./Diagram";
import { InlineText, Latex } from "./Latex";

export function Board({ task }: { task: Task }) {
  return (
    <article>
      <h1>{task.title}</h1>
      <p className="course">
        {task.subject}, {task.level}
      </p>
      {task.blocks.map((block, index) => (
        <BlockView key={index} taskId={task.id} block={block} />
      ))}
    </article>
  );
}

export function BlockView({ taskId, block }: { taskId: string; block: Block }) {
  switch (block.type) {
    case "text":
      return (
        <div className="text-block">
          <p>
            <InlineText text={block.text} />
          </p>
          {block.marks !== null && (
            <p className="marks">
              {block.marks} {block.marks === 1 ? "mark" : "marks"}
            </p>
          )}
        </div>
      );
    case "formula":
      return (
        // Focusable so that a long formula can be scrolled with the keyboard.
        <div className="formula" role="group" aria-label="Formula" tabIndex={0}>
          <Latex latex={block.latex} display />
        </div>
      );
    case "diagram":
      return block.shapes.every((shape) => KNOWN_SHAPES.has(shape.type)) ? (
        <Diagram block={block} />
      ) : (
        // A drawing with something missing would mislead.
        <UnknownBlock block={block} />
      );
    case "image":
      return <Picture taskId={taskId} block={block} />;
    case "choice":
      return (
        <ol className="choice">
          {block.options.map((option, index) => (
            <li key={index}>
              {option.blocks.map((content, position) => (
                <BlockView key={position} taskId={taskId} block={content} />
              ))}
            </li>
          ))}
        </ol>
      );
    default:
      // Never reached by the types above, so forgetting one is a type error.
      return <UnknownBlock block={block satisfies never} />;
  }
}

/** Shown when this page is older than the task, or was left open during an update. */
function UnknownBlock({ block }: { block: object }) {
  const description = "description" in block ? block.description : null;
  return (
    <div className="missing-block">
      <p>This part of the task can't be shown. Reload the page to get the latest version.</p>
      {typeof description === "string" && <p>It shows: {description}</p>}
    </div>
  );
}

function Picture({ taskId, block }: { taskId: string; block: ImageBlock }) {
  const [failed, setFailed] = useState(false);

  if (failed) {
    return (
      <div className="missing-block broken-image">
        <p>This image could not be loaded. It shows:</p>
        <p>{block.description}</p>
      </div>
    );
  }
  return (
    <img
      src={`/api/tasks/${taskId}/media/${block.path}`}
      alt={block.description}
      width={block.width}
      height={block.height}
      onError={() => setFailed(true)}
    />
  );
}
