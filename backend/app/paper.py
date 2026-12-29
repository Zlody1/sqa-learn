"""Checks a whole past paper against its marking instructions, and adds its tasks.

`docs/past-papers.md` describes the folder that holds a paper.
"""

import hashlib
import re
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

from pydantic import Field, ValidationError

from app.task_file import TaskFileError, read_task
from app.tasks import Level, Model, Name, Task

PAPER_JSON = "paper.json"

# Where a part is: the section, or None if there is only one, and its number.
type Place = tuple[str | None, str]

PartNumber = Annotated[str, Field(pattern=r"^[0-9]+(\([a-z]+\))*$")]
Marks = Annotated[int, Field(ge=1, le=1000)]


class PaperError(ValueError):
    """The paper can't be added, for each of these reasons."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = problems


class Section(Model):
    # The `paper` of its tasks, such as "Paper 1" or "Section 2".
    paper: Name | None = None
    # A list and not an object, so that a repeated number is noticed.
    parts: Annotated[list[tuple[PartNumber, Marks]], Field(min_length=1)]


class Document(Model):
    """What the question paper or the marking instructions say about themselves."""

    subject: Name
    level: Level
    year: int
    # As printed, not added up from the parts.
    total_marks: Marks
    sections: Annotated[list[Section], Field(min_length=1)]

    def places(self) -> Iterator[tuple[Place, int]]:
        for section in self.sections:
            for number, marks in section.parts:
                yield (section.paper, number), marks


class Outline(Model):
    question_paper: Document
    marking_instructions: Document


@dataclass(frozen=True)
class PaperTask:
    file: Path
    data: bytes
    task: Task


@dataclass(frozen=True)
class Paper:
    outline: Outline
    tasks: list[PaperTask]
    # Changes with anything in the paper, so a review only counts for what was reviewed.
    review_code: str


def _name(place: Place) -> str:
    section, number = place
    return f"{section} {number}" if section else number


def _places(task: Task) -> Iterator[tuple[Place, int]]:
    """Part "b-ii" of question 3 is 3(b)(ii) in the paper."""
    for part, marks in task.part_marks:
        steps = part.split("-") if part else []
        number = (task.question_number or "") + "".join(f"({step})" for step in steps)
        yield (task.paper, number), marks


def _repeated(places: Iterable[tuple[Place, int]], where: str) -> list[str]:
    counts = Counter(place for place, _ in places)
    return [
        f"{_name(place)} is {count} times in {where}"
        for place, count in counts.items()
        if count > 1
    ]


def _compare(
    first: dict[Place, int], first_name: str, second: dict[Place, int], second_name: str
) -> list[str]:
    problems = [
        f"{_name(place)} is in {first_name}, but not in {second_name}"
        for place in first
        if place not in second
    ]
    problems += [
        f"{_name(place)} is in {second_name}, but not in {first_name}"
        for place in second
        if place not in first
    ]
    problems += [
        f"{_name(place)} has {marks} marks in {first_name}, "
        f"but {second[place]} in {second_name}"
        for place, marks in first.items()
        if place in second and second[place] != marks
    ]
    return problems


def _document_problems(document: Document, name: str) -> list[str]:
    problems = _repeated(document.places(), name)
    total = sum(marks for _, marks in document.places())
    if total != document.total_marks:
        problems.append(
            f"the parts in {name} add up to {total} marks, "
            f"but its total is {document.total_marks}"
        )
    return problems


def _task_problems(document: Document, tasks: list[PaperTask]) -> list[str]:
    problems = []
    for entry in tasks:
        task = entry.task
        if task.question_number is None:
            problems.append(f"{entry.file.name} has no question number")
        for field in ("subject", "level", "year"):
            theirs, ours = getattr(task, field), getattr(document, field)
            if theirs != ours:
                problems.append(
                    f"{entry.file.name} has the {field} {theirs!r}, not {ours!r}"
                )
    counts = Counter(entry.task.id for entry in tasks)
    problems += [
        f"{count} tasks have the id {id!r}" for id, count in counts.items() if count > 1
    ]
    return problems


def find_problems(outline: Outline, tasks: list[PaperTask]) -> list[str]:
    questions, instructions = outline.question_paper, outline.marking_instructions
    problems = [
        f"the question paper has the {field} {getattr(questions, field)!r}, "
        f"but the marking instructions {getattr(instructions, field)!r}"
        for field in ("subject", "level", "year", "total_marks")
        if getattr(questions, field) != getattr(instructions, field)
    ]
    problems += _document_problems(questions, "the question paper")
    problems += _document_problems(instructions, "the marking instructions")
    problems += _compare(
        dict(questions.places()),
        "the question paper",
        dict(instructions.places()),
        "the marking instructions",
    )
    problems += _task_problems(questions, tasks)
    in_tasks = [place for entry in tasks for place in _places(entry.task)]
    problems += _repeated(in_tasks, "the tasks")
    problems += _compare(
        dict(questions.places()), "the question paper", dict(in_tasks), "the tasks"
    )
    return problems


def read_paper(folder: Path) -> Paper:
    """Read a paper's folder, raising PaperError if anything in it doesn't match."""
    try:
        data = (folder / PAPER_JSON).read_bytes()
        outline = Outline.model_validate_json(data)
    except (OSError, ValidationError) as error:
        raise PaperError([f"{PAPER_JSON} can't be used: {error}"]) from error

    digest = hashlib.sha256(data)
    tasks, problems = [], []
    for file in sorted(folder.glob("*.zip")):
        try:
            content = file.read_bytes()
            tasks.append(PaperTask(file, content, read_task(file)[0]))
        except (OSError, TaskFileError) as error:
            problems.append(str(error))
            continue
        digest.update(hashlib.sha256(content).digest())
    problems += find_problems(outline, tasks)
    if problems:
        raise PaperError(problems)
    return Paper(outline, tasks, digest.hexdigest()[:12])


def _subject_key(name: str) -> str:
    """Subjects with the same key would share an address, or look the same in the menu."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _find_targets(paper: Paper, folder: Path) -> dict[Path, bytes]:
    """The files to write in `folder`: the same ones if the paper was added before."""
    problems = []
    existing: dict[str, tuple[Path, Task]] = {}
    for file in sorted(folder.glob("*.zip")):
        try:
            task = read_task(file)[0]
        except (OSError, TaskFileError) as error:
            problems.append(f"already in {folder}: {error}")
            continue
        existing[task.id] = (file, task)

    subject = paper.outline.question_paper.subject
    for other in sorted({task.subject for _, task in existing.values()}):
        if other != subject and _subject_key(other) == _subject_key(subject):
            problems.append(
                f"the subject {subject!r} is already spelled {other!r} in {folder}"
            )

    def question(task: Task) -> tuple[object, ...]:
        return (
            _subject_key(task.subject),
            task.level,
            task.year,
            task.paper,
            task.question_number,
        )

    ids = {question(entry.task): entry.task.id for entry in paper.tasks}
    targets = {}
    for entry in paper.tasks:
        target, old = existing.get(
            entry.task.id, (folder / f"{entry.task.id}.zip", entry.task)
        )
        if question(old) != question(entry.task):
            problems.append(f"another task in {folder} has the id {old.id!r}")
        targets[target] = entry.data
    for file, task in existing.values():
        if ids.get(question(task), task.id) != task.id:
            problems.append(
                f"{file.name} already has question {task.question_number} of this paper"
            )
    kept = {file for file, _ in existing.values()}
    problems += [
        f"{file.name} is already used for something else"
        for file in targets
        if file.exists() and file not in kept
    ]
    if problems:
        raise PaperError(problems)
    return targets


def add_paper(paper: Paper, folder: Path) -> None:
    """Add every task of the paper to the folder, or none of them."""
    targets = _find_targets(paper, folder)
    before = {file: file.read_bytes() if file.exists() else None for file in targets}
    drafts = {file: file.with_name(f"{file.name}.tmp") for file in targets}
    try:
        # Everything that can fill the disk happens before any task changes.
        for file, data in targets.items():
            drafts[file].write_bytes(data)
        for file, draft in drafts.items():
            draft.replace(file)
    except BaseException:
        for file, old in before.items():
            if old is None:
                file.unlink(missing_ok=True)
            elif file.read_bytes() != old:
                file.write_bytes(old)
        raise
    finally:
        for draft in drafts.values():
            draft.unlink(missing_ok=True)
