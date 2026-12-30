import { useState } from "react";

import { getTasks } from "./api";
import "./menu.css";
import {
  isFromPaper,
  levelsToOffer,
  matchingTopics,
  onTopic,
  papersOf,
  slug,
  subjectsOf,
  topicsOf,
  type Paper,
} from "./papers";
import type { TaskListItem } from "./tasks";
import { TopicBox } from "./TopicBox";
import { useLoaded } from "./useLoaded";

const USUAL_LEVEL = "National 5";

/** The list of subjects or, with a subject from the address, that subject's past papers. */
export function MenuPage({ subject }: { subject?: string }) {
  const tasks = useLoaded(getTasks);

  return (
    <div className="menu-page">
      <header className="top-menu">
        <nav aria-label="Main">
          <a href="/" aria-current={subject === undefined ? "page" : undefined}>
            Subjects
          </a>
        </nav>
      </header>
      <main>
        {tasks.kind === "loading" && <p role="status">Loading…</p>}
        {tasks.kind === "error" && (
          <p role="alert">The subjects could not be loaded. Please try again.</p>
        )}
        {tasks.kind === "ready" &&
          (subject === undefined ? (
            <Subjects tasks={tasks.value} />
          ) : (
            <Subject tasks={tasks.value} address={subject} />
          ))}
      </main>
    </div>
  );
}

function Subjects({ tasks }: { tasks: TaskListItem[] }) {
  return (
    <>
      <h1>Choose a subject</h1>
      {tasks.length === 0 && <p>There are no subjects yet.</p>}
      <ul className="menu-list">
        {subjectsOf(tasks).map((subject) => (
          <li key={subject}>
            <a className="menu-item" href={`/subjects/${slug(subject)}`}>
              <span className="name">{subject}</span>
              <span className="detail">
                {contents(tasks.filter((task) => task.subject === subject))}
              </span>
            </a>
          </li>
        ))}
      </ul>
    </>
  );
}

function contents(tasks: TaskListItem[]): string {
  const fromPapers = tasks.filter(isFromPaper);
  if (fromPapers.length === 0) return "No past papers yet";
  const papers = count(papersOf(tasks).length, "past paper");
  return `${papers}, ${count(fromPapers.length, "question")}`;
}

function count(number: number, thing: string): string {
  return `${number} ${thing}${number === 1 ? "" : "s"}`;
}

function Subject(props: { tasks: TaskListItem[]; address: string }) {
  const subject = subjectsOf(props.tasks).find((name) => slug(name) === props.address);
  if (subject === undefined) {
    return <p role="alert">There is no such subject. Choose one from the list of subjects.</p>;
  }
  const tasks = props.tasks.filter((task) => task.subject === subject && isFromPaper(task));
  const levels = levelsToOffer(tasks);
  const level = chosenLevel(levels, tasks);
  const atLevel = tasks.filter((task) => task.level === level);

  return (
    <>
      <h1>{subject}</h1>
      <Levels levels={levels} level={level} />
      {atLevel.length === 0 ? (
        <p>There are no past papers at {level} yet. Choose another level above.</p>
      ) : (
        <TopicSearch tasks={atLevel} />
      )}
    </>
  );
}

/** The level in the address or, without one, the usual level if the subject has anything there. */
function chosenLevel(levels: string[], tasks: TaskListItem[]): string {
  const address = new URLSearchParams(window.location.search).get("level");
  const used = levels.filter((level) => tasks.some((task) => task.level === level));
  return (
    levels.find((level) => slug(level) === address) ??
    used.find((level) => level === USUAL_LEVEL) ??
    used[0] ??
    USUAL_LEVEL
  );
}

function Levels({ levels, level }: { levels: string[]; level: string }) {
  return (
    <nav className="levels" aria-labelledby="level-title">
      <p id="level-title">Level</p>
      <ul>
        {levels.map((name) => (
          <li key={name}>
            <a
              href={`${window.location.pathname}?level=${slug(name)}`}
              aria-current={name === level ? "true" : undefined}
            >
              {name}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}

function TopicSearch({ tasks }: { tasks: TaskListItem[] }) {
  const [text, setText] = useState(
    () => new URLSearchParams(window.location.search).get("topic") ?? "",
  );
  const searching = text.trim() !== "";
  const found = searching ? onTopic(tasks, text) : tasks;

  function search(topic: string) {
    setText(topic);
    // Kept in the address, so going back from a question returns to the same list.
    const address = new URL(window.location.href);
    if (topic.trim() === "") address.searchParams.delete("topic");
    else address.searchParams.set("topic", topic);
    window.history.replaceState(null, "", address);
  }

  return (
    <>
      <TopicBox text={text} topics={matchingTopics(tasks, text)} onSearch={search} />
      <AllTopics topics={topicsOf(tasks)} text={text} onSearch={search} />
      <p className="found" role="status">
        {searching &&
          (found.length === 0
            ? `No topic matches “${text.trim()}”.`
            : `${count(found.length, "question")} found`)}
      </p>
      {found.length > 0 && <Papers tasks={found} open={searching} />}
    </>
  );
}

/** Every topic as a button. Pressing the chosen one again shows all questions. */
function AllTopics(props: { topics: string[]; text: string; onSearch: (text: string) => void }) {
  const wanted = props.text.trim().toLowerCase();
  if (props.topics.length === 0) return null;
  return (
    <section className="all-topics" aria-labelledby="topics-title">
      <h2 id="topics-title">All topics</h2>
      <ul>
        {props.topics.map((topic) => {
          const chosen = topic.toLowerCase() === wanted;
          return (
            <li key={topic}>
              <button
                type="button"
                aria-pressed={chosen}
                onClick={() => props.onSearch(chosen ? "" : topic)}
              >
                {topic}
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function Papers({ tasks, open }: { tasks: TaskListItem[]; open: boolean }) {
  return (
    <section aria-labelledby="papers-title">
      <h2 id="papers-title">Past papers</h2>
      <ul className="menu-list">
        {papersOf(tasks).map((paper) => (
          // The key starts the papers afresh when a search starts or ends.
          <li key={`${paper.name} ${open}`}>
            <PaperView paper={paper} open={open} />
          </li>
        ))}
      </ul>
    </section>
  );
}

function PaperView({ paper, open }: { paper: Paper; open: boolean }) {
  return (
    <details className="paper" open={open}>
      <summary className="menu-item">
        <span className="name">{paper.name}</span>
        <span className="detail">{count(paper.questions.length, "question")}</span>
      </summary>
      <ul>
        {paper.questions.map((task) => (
          <li key={task.id}>
            <a href={`/tasks/${task.id}`}>
              {task.question_number !== null && <strong>{task.question_number}. </strong>}
              {task.title}
            </a>
          </li>
        ))}
      </ul>
    </details>
  );
}
