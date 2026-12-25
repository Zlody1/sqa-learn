import { useState } from "react";

import type { Block, ImageBlock, Task } from "../tasks";
import "./board.css";
import { Diagram } from "./Diagram";
import { InlineText, Latex } from "./Latex";

export function Board({ task }: { task: Task }) {
  return (
    <article>
      <h1>{task.title}</h1>
      <p className="course">
        {task.subject}, {task.level}
      </p>
      {task.blocks.map((block, index) => (
        <BlockView key={index} block={block} />
      ))}
    </article>
  );
}

function BlockView({ block }: { block: Block }) {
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
      return <Diagram block={block} />;
    case "image":
      return <Picture block={block} />;
  }
}

function Picture({ block }: { block: ImageBlock }) {
  const [failed, setFailed] = useState(false);

  if (failed) {
    return (
      <div className="broken-image">
        <p>This image could not be loaded. It shows:</p>
        <p>{block.description}</p>
      </div>
    );
  }
  return (
    <img
      src={`/task-images/${block.path}`}
      alt={block.description}
      width={block.width}
      height={block.height}
      onError={() => setFailed(true)}
    />
  );
}
