import { getTask } from "./api";
import { BackButton } from "./BackButton";
import { Answers } from "./board/Answers";
import { Board } from "./board/Board";
import { slug } from "./papers";
import { useLoaded } from "./useLoaded";

export function TaskPage({ id }: { id: string }) {
  const task = useLoaded(() => getTask(id));
  const subject =
    task.kind === "ready"
      ? `/subjects/${slug(task.value.subject)}?level=${slug(task.value.level)}`
      : "/";

  return (
    <div className="board-page">
      <main>
        <div className="task-bar">
          <BackButton otherwise={subject} />
          <nav className="path" aria-label="Path">
            <a href="/">Subjects</a>
            {task.kind === "ready" && <a href={subject}>{task.value.subject}</a>}
          </nav>
        </div>
        {task.kind === "loading" && <p role="status">Loading the task…</p>}
        {task.kind === "error" && (
          <p role="alert">This task could not be loaded. Check the address or try again.</p>
        )}
        {task.kind === "ready" && (
          <>
            <Board task={task.value} />
            <Answers task={task.value} />
            {task.value.source && <p className="source">Source: {task.value.source}</p>}
          </>
        )}
      </main>
    </div>
  );
}
