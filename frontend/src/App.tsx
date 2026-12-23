import { useState, type SubmitEvent } from "react";

import { echo } from "./api";

type Status =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "success"; message: string }
  | { kind: "error" };

export function App() {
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
    <main>
      <h1>Welcome to SQA Learn</h1>
      <p>Practise for your SQA exams. Subjects and questions are on the way.</p>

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
    </main>
  );
}
