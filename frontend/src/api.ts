import type { Answer, Task, TaskListItem } from "./tasks";

export interface EchoResponse {
  message: string;
}

export async function echo(message: string): Promise<EchoResponse> {
  const response = await fetch("/api/echo", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
  if (!response.ok) throw new Error(`Echo failed with status ${response.status}`);
  return (await response.json()) as EchoResponse;
}

async function get(path: string): Promise<unknown> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path} failed with status ${response.status}`);
  return response.json();
}

export async function getTasks(): Promise<TaskListItem[]> {
  return (await get("/api/tasks")) as TaskListItem[];
}

export async function getTask(id: string): Promise<Task> {
  return (await get(`/api/tasks/${encodeURIComponent(id)}`)) as Task;
}

export async function getAnswers(id: string): Promise<Answer[]> {
  const reply = await get(`/api/tasks/${encodeURIComponent(id)}/answers`);
  return (reply as { answers: Answer[] }).answers;
}
