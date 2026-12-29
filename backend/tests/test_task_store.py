import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main
from app.task_file import write_task
from app.task_store import TaskStore
from tests.test_task_file import CONTENT, PNG

IMAGE_URL = "/api/tasks/t/media/map.png"


def add(
    folder: Path, name: str = "t.zip", image: bytes = PNG, **changes: str | int
) -> Path:
    file = folder / name
    write_task(file, CONTENT | changes, {"map.png": image})
    return file


def test_updated_task_shows_its_new_text_and_image_without_a_restart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    add(tmp_path)
    monkeypatch.setattr(main, "store", TaskStore(tmp_path))
    client = TestClient(main.app)
    old = client.get(IMAGE_URL)
    assert old.content == PNG

    add(tmp_path, image=PNG + b" v2", title="New title")

    assert client.get("/api/tasks/t").json()["title"] == "New title"
    new = client.get(IMAGE_URL, headers={"If-None-Match": old.headers["etag"]})
    assert (new.status_code, new.content) == (200, PNG + b" v2")


def test_notices_added_and_removed_files(tmp_path: Path) -> None:
    store = TaskStore(tmp_path)
    assert store.tasks() == {}

    file = add(tmp_path)
    assert list(store.tasks()) == ["t"]

    file.unlink()
    assert store.tasks() == {}


def test_reads_only_changed_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    add(tmp_path)
    store = TaskStore(tmp_path)
    task = store.tasks()["t"].task

    add(tmp_path, "other.zip", id="other")

    assert store.tasks()["t"].task is task
    monkeypatch.setattr("app.task_store.read_task", None)
    assert set(store.tasks()) == {"t", "other"}


def test_bad_file_only_hides_its_own_task(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    add(tmp_path)
    other = add(tmp_path, "other.zip", id="other")
    store = TaskStore(tmp_path)
    whole = other.read_bytes()

    # As in the middle of an upload.
    other.write_bytes(whole[:100])
    assert list(store.tasks()) == ["t"]
    assert "other.zip" in caplog.text

    other.write_bytes(whole)
    assert set(store.tasks()) == {"t", "other"}


def test_first_file_wins_when_two_have_one_id(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    first = add(tmp_path, "1-a.zip", title="First")
    add(tmp_path, "2-b.zip", title="Second")
    store = TaskStore(tmp_path)

    assert store.tasks()["t"].task.title == "First"
    assert "2-b.zip has the same id as 1-a.zip" in caplog.text

    first.unlink()
    assert store.tasks()["t"].task.title == "Second"


def test_media_of_a_file_removed_after_lookup(tmp_path: Path) -> None:
    file = add(tmp_path)
    stored = TaskStore(tmp_path).tasks()["t"]

    os.remove(file)

    assert stored.media("map.png") is None


def test_only_past_paper_questions_come_with_their_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    add(tmp_path, "paper.zip", id="paper", year=2025, source="Copyright © Example")
    add(tmp_path, "own.zip", id="own", source="Written for a test")
    monkeypatch.setattr(main, "store", TaskStore(tmp_path))
    client = TestClient(main.app)

    assert client.get("/api/tasks/paper").json()["source"] == "Copyright © Example"
    assert client.get("/api/tasks/own").json()["source"] is None
