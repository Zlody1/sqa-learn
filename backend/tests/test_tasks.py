from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app
from app.samples import SAMPLE_TASKS
from app.tasks import ImageBlock, Task

client = TestClient(app)
IMAGES = Path(__file__).parents[2] / "frontend" / "public" / "task-images"


def make_task(*blocks: dict[str, Any]) -> Task:
    return Task.model_validate(
        {"id": "t", "title": "T", "subject": "S", "level": "L", "blocks": blocks}
    )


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
def test_returns_task_that_matches_the_format(task_id: str) -> None:
    response = client.get(f"/api/tasks/{task_id}")

    assert response.status_code == 200
    assert Task.model_validate(response.json()) == SAMPLE_TASKS[task_id]


def test_unknown_task_is_not_found() -> None:
    assert client.get("/api/tasks/missing").status_code == 404


def test_samples_cover_every_block_type() -> None:
    types = {block.type for task in SAMPLE_TASKS.values() for block in task.blocks}

    assert types == {"text", "formula", "diagram", "image"}


def test_sample_task_ids_are_unique_and_ordered() -> None:
    files = list((Path(__file__).parents[1] / "app" / "sample_tasks").glob("*.json"))
    ids = [Task.model_validate_json(path.read_text("utf-8")).id for path in files]

    assert len(ids) == len(set(ids))
    assert list(SAMPLE_TASKS)[:3] == ["triangular-garden", "island-map", "pond-bridge"]
    assert list(SAMPLE_TASKS)[-3:] == [
        "basketball-volume",
        "lantern-roof",
        "storage-tower",
    ]


def test_sample_images_exist() -> None:
    blocks = [
        block
        for task in SAMPLE_TASKS.values()
        for block in task.blocks
        if isinstance(block, ImageBlock)
    ]

    assert blocks
    for block in blocks:
        file = IMAGES / block.path
        assert file.is_file()
        header = file.read_bytes()[:8]
        if file.suffix == ".png":
            assert header == b"\x89PNG\r\n\x1a\n"
        elif file.suffix == ".jpg":
            assert header[:3] == b"\xff\xd8\xff"
        elif file.suffix == ".webp":
            assert header[:4] == b"RIFF"


def test_accepts_every_block_and_shape() -> None:
    task = make_task(
        {"type": "text", "text": r"Solve $x^2 = 4$ for \$5", "marks": 2},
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

    assert len(task.blocks) == 4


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
