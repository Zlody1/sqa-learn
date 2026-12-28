import type { MouseEvent } from "react";

/** The list of questions the learner came from, with its level and topic, if they did. */
function previousList(): string | null {
  const { referrer } = document;
  return referrer.startsWith(`${window.location.origin}/subjects/`) ? referrer : null;
}

/** Goes back to that list or, after opening a question directly, to the given address. */
export function BackButton({ otherwise }: { otherwise: string }) {
  const list = previousList();

  function goBack(event: MouseEvent) {
    const newTab = event.ctrlKey || event.metaKey || event.shiftKey;
    // Going back in the history also keeps the list's scroll position. A new tab has none.
    if (list === null || newTab || window.history.length < 2) return;
    event.preventDefault();
    window.history.back();
  }

  return (
    <a className="back" href={list ?? otherwise} onClick={goBack}>
      Back
    </a>
  );
}
