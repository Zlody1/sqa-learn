import type { TaskListItem } from "./tasks";

const MAX_TOPICS = 8;

/** The levels that are always offered; others are added when there are tasks for them. */
const MAIN_LEVELS = ["National 4", "National 5", "Higher"];
const ALL_LEVELS = ["National 3", ...MAIN_LEVELS, "Advanced Higher"];

export interface Paper {
  name: string;
  questions: TaskListItem[];
}

/** "Computing Science" is "computing-science" in addresses. */
export function slug(name: string): string {
  return name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
}

export function levelsToOffer(tasks: TaskListItem[]): string[] {
  const used = new Set(tasks.map((task) => task.level));
  return ALL_LEVELS.filter((level) => MAIN_LEVELS.includes(level) || used.has(level));
}

export function subjectsOf(tasks: TaskListItem[]): string[] {
  return [...new Set(tasks.map((task) => task.subject))].sort((a, b) => a.localeCompare(b));
}

/** Topics to offer: the most common ones or, with a text, those that match it. */
export function topicsToOffer(tasks: TaskListItem[], text: string): string[] {
  const wanted = text.trim().toLowerCase();
  const uses = new Map<string, number>();
  for (const topic of tasks.flatMap((task) => task.topics)) {
    uses.set(topic, (uses.get(topic) ?? 0) + 1);
  }
  // The topic itself comes first, then those that start with the text.
  const closeness = (topic: string) =>
    topic.toLowerCase() === wanted ? 2 : Number(topic.toLowerCase().startsWith(wanted));
  return [...uses.keys()]
    .filter((topic) => topic.toLowerCase().includes(wanted))
    .sort(
      (a, b) =>
        closeness(b) - closeness(a) ||
        (uses.get(b) ?? 0) - (uses.get(a) ?? 0) ||
        a.localeCompare(b),
    )
    .slice(0, MAX_TOPICS);
}

/** Tasks on the topic with this name or, if there is none, on any topic that matches. */
export function onTopic(tasks: TaskListItem[], text: string): TaskListItem[] {
  const wanted = text.trim().toLowerCase();
  const having = (matches: (topic: string) => boolean) =>
    tasks.filter((task) => task.topics.some((topic) => matches(topic.toLowerCase())));
  const exact = having((topic) => topic === wanted);
  return exact.length > 0 ? exact : having((topic) => topic.includes(wanted));
}

export function isFromPaper(task: TaskListItem): boolean {
  return task.year !== null || task.paper !== null;
}

/** The past papers the tasks are from, newest first, with their questions in order. */
export function papersOf(tasks: TaskListItem[]): Paper[] {
  const papers = new Map<string, TaskListItem[]>();
  for (const task of tasks.filter(isFromPaper)) {
    const key = JSON.stringify([task.level, task.year, task.paper]);
    papers.set(key, [...(papers.get(key) ?? []), task]);
  }
  const number = (task: TaskListItem) => task.question_number ?? "";
  return [...papers.values()]
    .sort(
      ([a], [b]) =>
        (b?.year ?? 0) - (a?.year ?? 0) ||
        (a?.paper ?? "").localeCompare(b?.paper ?? "", "en", { numeric: true }),
    )
    .map((questions) => ({
      name: [questions[0]?.year, questions[0]?.paper].filter(Boolean).join(" "),
      questions: questions.sort((a, b) =>
        number(a).localeCompare(number(b), "en", { numeric: true }),
      ),
    }));
}
