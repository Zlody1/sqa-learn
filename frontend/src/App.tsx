import { useState, type SubmitEvent } from "react";

import { echo, getTasks } from "./api";
import { TaskPage } from "./TaskPage";
import type { TaskSummary } from "./tasks";
import { useLoaded } from "./useLoaded";

type Status =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "success"; message: string }
  | { kind: "error" };

export function App() {
  const taskId = /^\/tasks\/([^/]+)\/?$/.exec(window.location.pathname)?.[1];
  return taskId ? <TaskPage id={taskId} /> : <WelcomePage />;
}

function groupBySubject(tasks: TaskSummary[]): Array<[string, TaskSummary[]]> {
  const groups = new Map<string, TaskSummary[]>();
  for (const task of tasks) {
    const list = groups.get(task.subject);
    if (list) list.push(task);
    else groups.set(task.subject, [task]);
  }
  return Array.from(groups.entries());
}

function TaskList() {
  const tasks = useLoaded(getTasks);

  if (tasks.kind === "loading") return <p>Loading tasks…</p>;
  if (tasks.kind === "error") return <p>Tasks could not be loaded. Please try again.</p>;
  if (tasks.value.length === 0) return <p>There are no tasks yet.</p>;
  return (
    <div className="task-groups">
      {groupBySubject(tasks.value).map(([subject, items]) => (
        <section key={subject} className="task-group" aria-labelledby={`subject-${subject}`}>
          <h2 id={`subject-${subject}`}>{subject}</h2>
          <ul className="task-list">
            {items.map((task) => (
              <li key={task.id}>
                <a className="task-card" href={`/tasks/${task.id}`}>
                  <span className="task-title">{task.title}</span>
                  <span className="task-meta">
                    <span className="task-level">{task.level}</span>
                    <code className="task-path">/tasks/{task.id}</code>
                  </span>
                </a>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

function WelcomePage() {
  const [message, setMessage] = useState("");
  const [status, setStatus] = useState<Status>({ kind: "idle" });

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setStatus({ kind: "loading" });
    try {
      const reply = await echo(message);
      setStatus({ kind: "success", message: reply.message });
    } catch {
      setStatus({ kind: "error" });
    }
  }

  return (
    <main className="start-page">
      <header className="start-header">
        <h1>SQA Learn</h1>
        <p>Choose a task page below to open it on the board.</p>
      </header>

      <TaskList />

      <section className="api-check" aria-label="API check">
        <form onSubmit={handleSubmit}>
          <label htmlFor="message">Send a message to the API</label>
          <div className="row">
            <input
              id="message"
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              maxLength={1000}
              required
            />
            <button type="submit" disabled={status.kind === "loading"}>
              Send
            </button>
          </div>
        </form>

        <p role="status">
          {status.kind === "loading" && "Sending…"}
          {status.kind === "success" && `API replied: ${status.message}`}
          {status.kind === "error" && "Could not reach the API. Please try again."}
        </p>
      </section>
    </main>
  );
}
