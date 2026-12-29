"""All the questions here are made up; none are from a real paper."""

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app import main
from app.paper import PaperError, add_paper, read_paper
from app.task_file import write_task
from app.task_store import TaskStore
from app.task_tool import main as tool

PARTS: dict[str | None, list[list[Any]]] = {
    "Section 1": [["1", 1]],
    "Section 2": [["1(a)", 2], ["1(b)(i)", 1], ["1(b)(ii)", 1]],
}
DOCUMENT = {"subject": "Biology", "level": "National 5", "year": 2026, "total_marks": 5}


def write_outline(folder: Path, **instructions: object) -> None:
    """The marking instructions can differ from the question paper."""
    sections = [{"paper": paper, "parts": parts} for paper, parts in PARTS.items()]
    document = DOCUMENT | {"sections": sections}
    outline = {
        "question_paper": document,
        "marking_instructions": document | instructions,
    }
    (folder / "paper.json").write_text(json.dumps(outline))


def add_task(
    folder: Path, id: str, parts: dict[str | None, int], **changes: object
) -> None:
    content = {
        "format_version": 1,
        "id": id,
        "title": "Made up",
        "subject": "Biology",
        "level": "National 5",
        "topics": ["Cells"],
        "year": 2026,
        "source": "Invented for a test",
        "question": [
            {"type": "text", "text": "Why?", "marks": marks}
            | ({"part": part} if part else {})
            for part, marks in parts.items()
        ],
        "answers": [
            {"type": "text", "accepted": ["Because"]} | ({"part": part} if part else {})
            for part in parts
        ],
    }
    write_task(folder / f"{id}.zip", content | changes, {})


def add_second_task(
    folder: Path, parts: dict[str | None, int] | None = None, **changes: object
) -> None:
    values = {"paper": "Section 2", "question_number": "1"} | changes
    add_task(folder, "bio-s2-1", parts or {"a": 2, "b-i": 1, "b-ii": 1}, **values)


@pytest.fixture
def paper(tmp_path: Path) -> Path:
    folder = tmp_path / "paper"
    folder.mkdir()
    write_outline(folder)
    add_task(folder, "bio-s1-1", {None: 1}, paper="Section 1", question_number="1")
    add_second_task(folder)
    return folder


@pytest.fixture
def tasks(tmp_path: Path) -> Path:
    folder = tmp_path / "tasks"
    folder.mkdir()
    return folder


def problems(folder: Path) -> str:
    with pytest.raises(PaperError) as error:
        read_paper(folder)
    return str(error.value)


def contents(folder: Path) -> dict[str, bytes]:
    return {file.name: file.read_bytes() for file in folder.iterdir()}


def test_accepts_a_paper_whose_sections_number_from_one(paper: Path) -> None:
    assert [entry.task.id for entry in read_paper(paper).tasks] == [
        "bio-s1-1",
        "bio-s2-1",
    ]


@pytest.mark.parametrize(
    ("field", "value"),
    [("subject", "Physics"), ("level", "Higher"), ("year", 2025)],
)
def test_reports_instructions_for_another_paper(
    paper: Path, field: str, value: object
) -> None:
    write_outline(paper, **{field: value})
    assert f"the question paper has the {field}" in problems(paper)


@pytest.mark.parametrize(
    ("parts", "message"),
    [
        (
            [["1(a)", 2], ["1(b)(i)", 1]],
            "1(b)(ii) is in the question paper, but not in the marking",
        ),
        (
            [["1(a)", 2], ["1(b)(i)", 1], ["1(b)(ii)", 1], ["1(c)", 1]],
            "1(c) is in the marking instructions, but not in the question",
        ),
        (
            [["1(a)", 1], ["1(b)(i)", 2], ["1(b)(ii)", 1]],
            "1(a) has 2 marks in the question paper, but 1 in the marking",
        ),
        (
            [["1(a)", 2], ["1(a)", 2]],
            "Section 2 1(a) is 2 times in the marking instructions",
        ),
    ],
)
def test_reports_answers_that_do_not_match(
    paper: Path, parts: list[Any], message: str
) -> None:
    sections = [
        {"paper": "Section 1", "parts": PARTS["Section 1"]},
        {"paper": "Section 2", "parts": parts},
    ]
    write_outline(paper, sections=sections)
    assert message in problems(paper)


def test_reports_a_section_missing_from_both_documents(paper: Path) -> None:
    """As when only one of a paper's booklets was found."""
    outline = json.loads((paper / "paper.json").read_text())
    for document in outline.values():
        del document["sections"][0]
    (paper / "paper.json").write_text(json.dumps(outline))
    (paper / "bio-s1-1.zip").unlink()
    assert "add up to 4 marks, but its total is 5" in problems(paper)


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"parts": {"a": 2, "b-i": 1}}, "Section 2 1(b)(ii) is in the question paper"),
        (
            {"parts": {"a": 1, "b-i": 1, "b-ii": 1}},
            "Section 2 1(a) has 2 marks in the question paper, but 1 in the tasks",
        ),
        ({"paper": "Section 1"}, "Section 1 1(a) is in the tasks, but not in"),
        ({"year": 2025}, "bio-s2-1.zip has the year 2025, not 2026"),
        ({"subject": "biology"}, "has the subject 'biology', not 'Biology'"),
        ({"question_number": None}, "bio-s2-1.zip has no question number"),
    ],
)
def test_reports_tasks_that_do_not_match(
    paper: Path, changes: dict[str, Any], message: str
) -> None:
    add_second_task(paper, **changes)
    assert message in problems(paper)


def test_reports_missing_repeated_and_broken_tasks(paper: Path) -> None:
    (paper / "copy.zip").write_bytes((paper / "bio-s2-1.zip").read_bytes())
    (paper / "bio-s1-1.zip").write_bytes(b"broken")
    found = problems(paper)
    assert "2 tasks have the id 'bio-s2-1'" in found
    assert "Section 2 1(a) is 2 times in the tasks" in found
    assert "bio-s1-1.zip: not a readable zip" in found
    assert "Section 1 1 is in the question paper, but not in the tasks" in found


def test_new_subject_is_listed_without_a_restart(
    paper: Path, tasks: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The menu shows every subject in this list."""
    add_task(tasks, "maths", {None: 1}, subject="Mathematics")
    monkeypatch.setattr(main, "store", TaskStore(tasks))
    client = TestClient(main.app)
    assert {task["subject"] for task in client.get("/api/tasks").json()} == {
        "Mathematics"
    }

    add_paper(read_paper(paper), tasks)

    listed = client.get("/api/tasks").json()
    assert {task["subject"] for task in listed} == {"Mathematics", "Biology"}
    assert {task["paper"] for task in listed if task["subject"] == "Biology"} == {
        "Section 1",
        "Section 2",
    }


def test_adding_a_corrected_paper_replaces_its_files(paper: Path, tasks: Path) -> None:
    add_paper(read_paper(paper), tasks)
    (tasks / "bio-s2-1.zip").rename(tasks / "7-renamed.zip")
    add_second_task(paper, title="Corrected")

    add_paper(read_paper(paper), tasks)

    assert set(contents(tasks)) == {"bio-s1-1.zip", "7-renamed.zip"}
    assert {stored.task.title for stored in TaskStore(tasks).tasks().values()} == {
        "Made up",
        "Corrected",
    }


@pytest.mark.parametrize("spelling", ["biology", "Biology ", "BIOLOGY"])
def test_rejects_another_spelling_of_a_subject(
    paper: Path, tasks: Path, spelling: str
) -> None:
    add_task(tasks, "other", {None: 1}, subject=spelling)
    before = contents(tasks)
    with pytest.raises(PaperError, match="is already spelled"):
        add_paper(read_paper(paper), tasks)
    assert contents(tasks) == before


@pytest.mark.parametrize(
    ("id", "changes", "message"),
    [
        ("bio-s2-1", {"year": 2020}, "another task in .* has the id 'bio-s2-1'"),
        (
            "old-id",
            {"paper": "Section 2", "question_number": "1"},
            "old-id.zip already has question 1 of this paper",
        ),
    ],
)
def test_rejects_a_clash_with_a_task_that_is_there(
    paper: Path, tasks: Path, id: str, changes: dict[str, Any], message: str
) -> None:
    add_task(tasks, id, {None: 1}, **changes)
    before = contents(tasks)
    with pytest.raises(PaperError, match=message):
        add_paper(read_paper(paper), tasks)
    assert contents(tasks) == before


def test_failure_halfway_leaves_the_tasks_as_they_were(
    paper: Path, tasks: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    add_paper(read_paper(paper), tasks)
    (tasks / "bio-s1-1.zip").unlink()
    before = contents(tasks)
    add_second_task(paper, title="Corrected")
    replace = Path.replace

    def fail_on_second(self: Path, target: Path) -> Path:
        if target.name == "bio-s2-1.zip":
            raise OSError("disk error")
        return replace(self, target)

    changed = read_paper(paper)
    monkeypatch.setattr(Path, "replace", fail_on_second)
    with pytest.raises(OSError, match="disk error"):
        add_paper(changed, tasks)
    assert contents(tasks) == before


def test_tool_adds_only_the_version_that_was_reviewed(
    paper: Path, tasks: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert tool(["check-paper", str(paper)]) == 0
    code = capsys.readouterr().out.split()[-1]
    add = ["add-paper", str(paper), str(tasks), "--reviewed"]

    add_second_task(paper, title="Changed after the review")
    assert tool([*add, code]) == 1
    assert "isn't the version that was reviewed" in capsys.readouterr().err
    assert contents(tasks) == {}

    assert tool(["check-paper", str(paper)]) == 0
    code = capsys.readouterr().out.split()[-1]
    assert tool([*add, code]) == 0
    assert set(contents(tasks)) == {"bio-s1-1.zip", "bio-s2-1.zip"}


def test_tool_lists_every_problem(
    paper: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    add_second_task(paper, parts={"a": 1, "b-i": 1})
    assert tool(["check-paper", str(paper)]) == 1
    assert capsys.readouterr().err.count("Problem: ") == 2
