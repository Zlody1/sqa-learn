import { useState, type SubmitEvent } from "react";

import { echo } from "./api";

type Status =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "success"; message: string }
  | { kind: "error" };

/** For checking by hand that the page reaches the API. Nothing links here. */
export function ApiCheckPage() {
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
      <h1>API check</h1>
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
