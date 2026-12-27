from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import SAMPLE_TASKS as SAMPLES_FOLDER
from app.main import app
from app.task_store import TaskStore
from app.tasks import Task

client = TestClient(app)
SAMPLE_TASKS = TaskStore(SAMPLES_FOLDER).tasks()


ASKED = {"type": "text", "text": "Why?", "marks": 1}
ANSWER = {"type": "text", "accepted": ["Because"]}


def make_task(*blocks: dict[str, Any], **changes: Any) -> Task:  # noqa: ANN401
    """A valid task that asks one question after the given blocks."""
    return Task.model_validate(
        {
            "format_version": 1,
            "id": "t",
            "title": "T",
            "subject": "S",
            "level": "Higher",
            "topics": ["Area"],
            "source": "Original",
            "modified": "2026-12-26T14:30:00Z",
            "question": [*blocks, ASKED],
            "answers": [ANSWER],
        }
        | changes
    )


def part(name: str | None, marks: int | None = 1) -> dict[str, Any]:
    return {"type": "text", "text": "Why?", "marks": marks, "part": name}


def diagram(*shapes: dict[str, Any], **changes: Any) -> dict[str, Any]:  # noqa: ANN401
    return {
        "type": "diagram",
        "description": "A diagram",
        "width": 10,
        "height": 5,
        "shapes": shapes,
    } | changes


def image(**changes: Any) -> dict[str, Any]:  # noqa: ANN401
    return {
        "type": "image",
        "path": "maps/island.png",
        "description": "A map",
        "width": 80,
        "height": 60,
    } | changes


POINT = {"type": "point", "at": [1, 1]}


def test_lists_tasks_without_blocks() -> None:
    response = client.get("/api/tasks")

    assert response.status_code == 200
    assert len(response.json()) == 11
    assert response.json()[0] == {
        "id": "triangular-garden",
        "title": "A triangular garden",
        "subject": "Mathematics",
        "level": "National 5",
    }
    assert response.json()[-1]["id"] == "storage-tower"


@pytest.mark.parametrize("task_id", SAMPLE_TASKS)
def test_returns_question_without_answers(task_id: str) -> None:
    response = client.get(f"/api/tasks/{task_id}")

    task = SAMPLE_TASKS[task_id].task
    assert response.status_code == 200
    assert response.json() == {
        "id": task.id,
        "title": task.title,
        "subject": task.subject,
        "level": task.level,
        "blocks": [block.model_dump(mode="json") for block in task.question],
    }


def test_serves_media() -> None:
    response = client.get("/api/tasks/island-map/media/island-map.png")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.content.startswith(b"\x89PNG")


def test_browser_asks_whether_media_changed() -> None:
    url = "/api/tasks/island-map/media/island-map.png"
    first = client.get(url)

    assert first.headers["cache-control"] == "no-cache"
    same = client.get(url, headers={"If-None-Match": first.headers["etag"]})
    assert (same.status_code, same.content) == (304, b"")
    changed = client.get(url, headers={"If-None-Match": '"an older image"'})
    assert (changed.status_code, changed.content) == (200, first.content)


@pytest.mark.parametrize(
    "path",
    [
        "missing/media/island-map.png",
        "island-map/media/other.png",
        "island-map/media/task.json",
        "island-map/media/..%2F1-triangular-garden.zip",
        "triangular-garden/media/island-map.png",
    ],
)
def test_other_media_is_not_found(path: str) -> None:
    assert client.get(f"/api/tasks/{path}").status_code == 404


def test_unknown_task_is_not_found() -> None:
    assert client.get("/api/tasks/missing").status_code == 404


def test_samples_cover_every_block_type() -> None:
    types = {
        block.type for stored in SAMPLE_TASKS.values() for block in stored.task.question
    }

    assert types == {"text", "formula", "diagram", "image"}


def test_every_sample_is_valid_and_ordered() -> None:
    assert len(SAMPLE_TASKS) == len(list(SAMPLES_FOLDER.glob("*.zip"))) == 11
    assert list(SAMPLE_TASKS)[:3] == ["triangular-garden", "island-map", "pond-bridge"]
    assert list(SAMPLE_TASKS)[-3:] == [
        "basketball-volume",
        "lantern-roof",
        "storage-tower",
    ]


def test_accepts_every_block_and_shape() -> None:
    task = make_task(
        {"type": "text", "text": r"Solve $x^2 = 4$ for \$5"},
        {"type": "formula", "latex": "x^2"},
        diagram(
            POINT,
            {
                "type": "line",
                "start": [0, 0],
                "end": [10, 5],
                "dashed": True,
                "arrow": True,
            },
            {"type": "polygon", "points": [[0, 0], [10, 0], [0, 5]]},
            {"type": "circle", "centre": [5, 2.5], "radius": 2.5},
            {
                "type": "arc",
                "centre": [5, 0],
                "radius": 5,
                "start_angle": 0,
                "end_angle": 180,
            },
            {"type": "label", "at": [0, 0], "text": "$A$", "placement": "left"},
        ),
        image(),
    )

    assert len(task.question) == 5
    assert task.media == {"maps/island.png"}


@pytest.mark.parametrize(
    "block",
    [
        {"type": "video", "path": "a.mp4"},
        {"text": "no type"},
        {"type": "text", "text": " "},
        {"type": "text", "text": "cost $5"},
        {"type": "text", "text": "empty $$ formula"},
        {"type": "text", "text": "hi", "marks": 0},
        {"type": "text", "text": "hi", "html": "<b>hi</b>"},
        {"type": "formula", "latex": ""},
        image(path="../secret.png"),
        image(path="https://example.com/a.png"),
        image(path="drawing.svg"),
        image(description=""),
        image(width=0),
    ],
    ids=lambda block: str(block)[:60],
)
def test_rejects_invalid_blocks(block: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        make_task(block)


@pytest.mark.parametrize(
    "block",
    [
        diagram(),
        diagram(POINT, description=" "),
        diagram(POINT, width=0),
        diagram(POINT, height=float("inf")),
        diagram({"type": "star", "at": [1, 1]}),
        diagram({"type": "point", "at": [1]}),
        diagram({"type": "point", "at": [float("nan"), 1]}),
        diagram({"type": "point", "at": [11, 1]}),
        diagram({"type": "line", "start": [1, 1], "end": [1, 1]}),
        diagram({"type": "line", "start": [1, 1], "end": [1, 6]}),
        diagram({"type": "polygon", "points": [[0, 0], [1, 1]]}),
        diagram({"type": "polygon", "points": [[0, 0], [1, 1], [0, 0]]}),
        diagram({"type": "polygon", "points": [[0, 0], [1, 1], [2, 2]]}),
        diagram({"type": "circle", "centre": [5, 2], "radius": 3}),
        diagram({"type": "circle", "centre": [5, 2], "radius": 0}),
        diagram(
            {
                "type": "arc",
                "centre": [5, 2],
                "radius": 2,
                "start_angle": 30,
                "end_angle": 30,
            }
        ),
        diagram(
            {
                "type": "arc",
                "centre": [5, 2],
                "radius": 2,
                "start_angle": -10,
                "end_angle": 90,
            }
        ),
        diagram(
            {
                "type": "arc",
                "centre": [5, 2],
                "radius": 2,
                "start_angle": 0,
                "end_angle": 360,
            }
        ),
        diagram(
            {
                "type": "arc",
                "centre": [5, 2],
                "radius": 3,
                "start_angle": 180,
                "end_angle": 350,
            }
        ),
        diagram(
            {
                "type": "arc",
                "centre": [5, 2],
                "radius": 2,
                "start_angle": float("nan"),
                "end_angle": 90,
            }
        ),
        diagram(
            {
                "type": "line",
                "start": [0, 0],
                "end": [5, 5],
                "arrow": "maybe",
            }
        ),
        diagram({"type": "label", "at": [1, 1], "text": "$A"}),
    ],
    ids=[
        "no shapes",
        "blank description",
        "no width",
        "infinite height",
        "unknown shape",
        "missing coordinate",
        "not a number",
        "point outside",
        "line without length",
        "line outside",
        "two corners",
        "repeated corner",
        "flat polygon",
        "circle outside",
        "no radius",
        "zero-sweep arc",
        "negative arc angle",
        "full-circle arc angle",
        "arc outside",
        "nan arc angle",
        "invalid arrow flag",
        "unmatched dollar",
    ],
)
def test_rejects_invalid_diagrams(block: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        make_task(block)


def test_parts_have_their_own_answers_and_marks() -> None:
    task = make_task(
        question=[part("a", 2), {"type": "formula", "latex": "x"}, part("b-ii", 3)],
        answers=[
            ANSWER | {"part": "a"},
            {
                "part": "b-ii",
                "type": "number",
                "accepted": [{"value": 1.5, "tolerance": 0.1, "unit": "m"}],
            },
        ],
    )

    assert task.marks == 5
    assert task.answer_types == {"text", "number"}


def test_teacher_task_needs_no_paper_details_or_source() -> None:
    task = make_task(source=None, author="A Teacher")

    assert task.author == "A Teacher"
    assert (task.source, task.year, task.paper, task.question_number) == (None,) * 4
    assert make_task(source=None).author is None


@pytest.mark.parametrize(
    "changes",
    [
        {"source": None, "year": 2025},
        {"source": None, "paper": "Paper 1"},
        {"source": None, "question_number": "7"},
        {"author": " "},
        {"question": [{"type": "text", "text": "No marks"}]},
        {"question": [ASKED, ASKED], "answers": [ANSWER, ANSWER]},
        {"question": [part("a"), part("a")], "answers": [ANSWER | {"part": "a"}] * 2},
        {"question": [part("a"), part("b")], "answers": [ANSWER | {"part": "a"}]},
        {"answers": [ANSWER, ANSWER | {"part": "b"}]},
        {"question": [part("a", None), ASKED]},
        {"answers": []},
        {"answers": [{"type": "text"}]},
        {"answers": [{"type": "number", "accepted": []}]},
        {"answers": [{"type": "dance", "accepted": ["x"]}]},
        {"explanation": [{"blocks": [ASKED]}]},
        {"explanation": [{"blocks": []}]},
        {"topics": []},
        {"topics": ["Area", "Area"]},
        {"level": "Nat 5"},
        {"format_version": 2},
        {"modified": None},
        {"modified": "2026-12-26T14:30:00"},
        {"modified": "2026-12-26T14:30:00+01:00"},
        {"modified": "2026-13-26T14:30:00Z"},
    ],
    ids=lambda changes: str(changes)[:80],
)
def test_rejects_invalid_tasks(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        make_task(**changes)
