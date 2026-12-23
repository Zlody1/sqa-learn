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
