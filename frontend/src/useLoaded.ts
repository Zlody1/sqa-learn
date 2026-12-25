import { useEffect, useState } from "react";

export type Loaded<T> = { kind: "loading" } | { kind: "error" } | { kind: "ready"; value: T };

/** Loads once when the component mounts. */
export function useLoaded<T>(load: () => Promise<T>): Loaded<T> {
  const [start] = useState(() => load);
  const [state, setState] = useState<Loaded<T>>({ kind: "loading" });

  useEffect(() => {
    let current = true;
    start().then(
      (value) => current && setState({ kind: "ready", value }),
      () => current && setState({ kind: "error" }),
    );
    return () => {
      current = false;
    };
  }, [start]);

  return state;
}
