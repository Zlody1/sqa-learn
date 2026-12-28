import { getTask } from "./api";
import { Answers } from "./board/Answers";
import { Board } from "./board/Board";
import { useLoaded } from "./useLoaded";

export function TaskPage({ id }: { id: string }) {
  const task = useLoaded(() => getTask(id));

  return (
    <div className="board-page">
      <main>
        <a href="/">All tasks</a>
        {task.kind === "loading" && <p role="status">Loading the task…</p>}
        {task.kind === "error" && (
          <p role="alert">This task could not be loaded. Check the address or try again.</p>
        )}
        {task.kind === "ready" && (
          <>
            <Board task={task.value} />
            <Answers task={task.value} />
          </>
        )}
      </main>
    </div>
  );
}
