# /// script
# dependencies = ["pymupdf", "pydantic"]
# ///
"""Build a paper's folder, with paper.json and a task file for each question.

    uv run build_paper.py <content.py> <paper folder>

content.py is written by hand from the two documents, and stays outside the repo. It can use
every function below without importing it, and defines:

    PAPER = {"subject": "Mathematics", "level": "National 5", "year": 2026}
    ID = "n5-mathematics-2026"
    QUESTIONS = {"Paper 1": {"1": 3, "3(a)": 3}}      # marks, from the question papers
    INSTRUCTIONS = {"Paper 1": {"1": 3, "3(a)": 3}}   # from the marking instructions
    TOTALS = (90, 90)                                 # as printed in each document
    SOURCE = "National 5 Mathematics 2026, {paper}. ..."
    TASKS = [task("Paper 1", 1, "Title", ["Topic"], [question...], [answers...])]
"""

import argparse
import json
import runpy
import sys
import tempfile
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "backend"))
from app.task_tool import assemble

AWARDED = {"v": "earned", "1": "followed_through", "x": "lost", "^": "missing"}


def text(content: str) -> dict:
    return {"type": "text", "text": content}


def ask(content: str, marks: int, part: str | None = None) -> dict:
    """The text that asks for something, with its marks and part, such as "b-ii"."""
    block = {"type": "text", "text": content, "marks": marks}
    return block | ({"part": part} if part else {})


def formula(latex: str) -> dict:
    return {"type": "formula", "latex": latex}


def picture(name: str, pdf: str, page: int, area: tuple, description: str) -> dict:
    """Cut out of a page. `pdf` is next to content.py, and `area` is in points."""
    return {
        "type": "image",
        "path": f"{name}.png",
        "description": description,
        "cut": (pdf, page, area),
    }


def method(*marks: tuple[str, str] | str, name: str | None = None) -> dict:
    """One (reason, example) or reason for each mark."""
    rows = [(mark, None) if isinstance(mark, str) else mark for mark in marks]
    steps = [{"reason": r} | ({"example": e} if e else {}) for r, e in rows]
    return {"marks": steps} | ({"name": name} if name else {})


def common(response: str, marks: int, awarded: str = "") -> dict:
    """`awarded` has a character for each mark: v earned, 1 followed through, x lost, ^ missing."""
    shown = {"awarded": [AWARDED[mark] for mark in awarded]} if awarded else {}
    return {"response": response, "marks": marks} | shown


def number(accepted: list, part: str | None = None, **fields: object) -> dict:
    """`accepted` has numbers, or (number, unit)."""
    values = [
        {"value": a[0], "unit": a[1]} if isinstance(a, tuple) else {"value": a}
        for a in accepted
    ]
    return _answer("number", part, accepted=values, **fields)


def words(accepted: list[str], part: str | None = None, **fields: object) -> dict:
    return _answer("text", part, accepted=accepted, **fields)


def points(
    accepted: list[list[str]], part: str | None = None, **fields: object
) -> dict:
    """Each point is a list of the ways to say it, and is worth 1 mark."""
    return _answer("points", part, points=[{"accepted": a} for a in accepted], **fields)


def choice(correct: str, part: str | None = None, **fields: object) -> dict:
    return _answer("choice", part, correct=list(correct), **fields)


def _answer(kind: str, part: str | None, **fields: object) -> dict:
    return {"type": kind} | ({"part": part} if part else {}) | fields


def task(
    paper: str | None,
    question_number: int,
    title: str,
    topics: list[str],
    question: list[dict],
    answers: list[dict],
) -> dict:
    return {
        "title": title,
        "topics": topics,
        "paper": paper,
        "question_number": str(question_number),
        "question": question,
        "answers": answers,
    }


def _cut_pictures(value: object, source: Path, folder: Path) -> None:
    """Save every picture of the task, and add its size."""
    if isinstance(value, list):
        for item in value:
            _cut_pictures(item, source, folder)
    elif isinstance(value, dict):
        if "cut" in value:
            pdf, page, area = value.pop("cut")
            clip = pymupdf.Rect(area)
            # Twice the size it is shown at, so it's sharp on any screen.
            pymupdf.open(source / pdf)[page - 1].get_pixmap(dpi=192, clip=clip).save(
                folder / value["path"]
            )
            value["width"] = round(clip.width * 96 / 72)
            value["height"] = round(clip.height * 96 / 72)
        for item in list(value.values()):
            _cut_pictures(item, source, folder)


def _outline(content: dict, marks: dict, total: int) -> dict:
    sections = [
        ({"paper": paper} if paper else {})
        | {"parts": [list(p) for p in parts.items()]}
        for paper, parts in marks.items()
    ]
    return content["PAPER"] | {"total_marks": total, "sections": sections}


def _short(paper: str | None) -> str:
    """Paper 1 is -p1 in an id, and Section 2 is -s2."""
    if paper is None:
        return ""
    name, _, position = paper.partition(" ")
    return f"-{name[0].lower()}{position}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("content", type=Path)
    parser.add_argument("folder", type=Path)
    options = parser.parse_args()
    helpers = [
        text,
        ask,
        formula,
        picture,
        method,
        common,
        number,
        words,
        points,
        choice,
        task,
    ]
    content = runpy.run_path(str(options.content), {h.__name__: h for h in helpers})

    options.folder.mkdir(parents=True, exist_ok=True)
    for entry in content["TASKS"]:
        section = _short(entry["paper"])
        identifier = f"{content['ID']}{section}-q{int(entry['question_number']):02}"
        full = content["PAPER"] | entry | {"format_version": 1, "id": identifier}
        full["source"] = content["SOURCE"].format(paper=entry["paper"])
        if entry["paper"] is None:
            del full["paper"]
        with tempfile.TemporaryDirectory() as draft:
            _cut_pictures(full, options.content.parent, Path(draft))
            data = json.dumps(full, ensure_ascii=False, indent=2)
            (Path(draft) / "task.json").write_text(data)
            try:
                assemble(Path(draft), options.folder / f"{identifier}.zip")
            except ValueError as error:
                raise SystemExit(f"{identifier}: {error}") from error

    outline = {
        "question_paper": _outline(content, content["QUESTIONS"], content["TOTALS"][0]),
        "marking_instructions": _outline(
            content, content["INSTRUCTIONS"], content["TOTALS"][1]
        ),
    }
    (options.folder / "paper.json").write_text(json.dumps(outline, indent=2) + "\n")
    print(f"{options.folder}: {len(content['TASKS'])} tasks")


if __name__ == "__main__":
    main()
