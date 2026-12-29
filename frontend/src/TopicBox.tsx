import { useRef, useState, type KeyboardEvent } from "react";

interface Props {
  text: string;
  /** Topics that fit the text, best first. */
  topics: string[];
  onSearch: (text: string) => void;
}

function keepInView(option: HTMLElement | null) {
  option?.scrollIntoView({ block: "nearest" });
}

/** A text box whose dropdown suggests topics, and matching ones while the learner types. */
export function TopicBox({ text, topics, onSearch }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [open, setOpen] = useState(false);
  // The option chosen with the arrow keys, or -1.
  const [active, setActive] = useState(-1);
  const searching = text.trim() !== "";
  const shown = open && topics.length > 0;

  function show(next: boolean) {
    setOpen(next);
    setActive(-1);
  }

  function choose(topic: string) {
    onSearch(topic);
    show(false);
  }

  function handleKey(event: KeyboardEvent) {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step !== undefined && topics.length > 0) {
      event.preventDefault();
      if (!shown) show(true);
      else if (active === -1 && step === -1) setActive(topics.length - 1);
      else setActive((active + step + topics.length) % topics.length);
    } else if (event.key === "Enter" && !event.nativeEvent.isComposing) {
      const topic = topics[active] ?? (searching ? topics[0] : undefined);
      if (topic !== undefined) choose(topic);
    } else if (event.key === "Escape") {
      show(false);
    }
  }

  return (
    <div className="topic-search" role="search">
      <label htmlFor="topic">Topic</label>
      <div className="row">
        <div className="topic-box">
          <input
            ref={input}
            id="topic"
            role="combobox"
            aria-expanded={shown}
            aria-controls="topic-options"
            aria-autocomplete="list"
            aria-activedescendant={shown && active >= 0 ? `topic-${active}` : undefined}
            autoComplete="off"
            maxLength={100}
            placeholder="Type or choose a topic"
            value={text}
            onChange={(event) => {
              onSearch(event.target.value);
              show(true);
            }}
            onFocus={() => show(true)}
            onClick={() => show(true)}
            onBlur={() => show(false)}
            onKeyDown={handleKey}
          />
          {shown && (
            // Without this, pressing the mouse would close the list before the click counts.
            <div className="topic-options" onMouseDown={(event) => event.preventDefault()}>
              <p aria-hidden="true">{searching ? "Matching topics" : "Suggested topics"}</p>
              <ul
                id="topic-options"
                role="listbox"
                aria-label={searching ? "Matching topics" : "Suggested topics"}
              >
                {topics.map((topic, index) => (
                  <li
                    key={topic}
                    ref={index === active ? keepInView : undefined}
                    id={`topic-${index}`}
                    role="option"
                    aria-selected={index === active}
                    onClick={() => choose(topic)}
                  >
                    {topic}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
        {searching && (
          <button
            type="button"
            onClick={() => {
              onSearch("");
              input.current?.focus();
            }}
          >
            Clear
          </button>
        )}
      </div>
    </div>
  );
}
