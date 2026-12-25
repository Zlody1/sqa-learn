import katex from "katex";
import "katex/dist/katex.min.css";

function toHtml(latex: string, displayMode: boolean): string | null {
  try {
    // KaTeX escapes its input, and without `trust` it allows no links or custom HTML.
    return katex.renderToString(latex, { displayMode, strict: false, maxSize: 20 });
  } catch {
    return null;
  }
}

/** Shows LaTeX, or its source when KaTeX can't read it. */
export function Latex({ latex, display = false }: { latex: string; display?: boolean }) {
  const html = toHtml(latex, display);
  if (html === null) {
    return (
      <code className="broken-formula" title="This formula could not be displayed">
        {latex}
      </code>
    );
  }
  return <span dangerouslySetInnerHTML={{ __html: html }} />;
}

/** Plain text with LaTeX between dollar signs; `\$` is a literal dollar sign. */
export function InlineText({ text }: { text: string }) {
  return text
    .split(/(?<!\\)\$/)
    .map((part, index) =>
      index % 2 === 1 ? <Latex key={index} latex={part} /> : part.replaceAll("\\$", "$"),
    );
}
