import json
import re
import struct
import warnings
import zipfile
from pathlib import Path
from typing import Any

import pytest

from app import task_file
from app.samples import load_tasks
from app.task_file import TaskFileError, read_media, read_task, write_task
from app.task_tool import main, schema
from app.tasks import FORMAT_VERSION, Task

DOCS = Path(__file__).parents[2] / "docs"
PNG = b"\x89PNG\r\n\x1a\n rest of the picture"
OLD = "2020-01-01T00:00:00Z"
CONTENT: dict[str, Any] = {
    "format_version": 1,
    "id": "t",
    "title": "T",
    "subject": "S",
    "level": "Higher",
    "topics": ["Area"],
    "source": "Original",
    "modified": OLD,
    "question": [
        {
            "type": "image",
            "path": "map.png",
            "description": "A map",
            "width": 8,
            "height": 6,
        },
        {"type": "text", "text": "Why?", "marks": 1},
    ],
    "answers": [{"type": "text", "accepted": ["Because"]}],
}


def without(field: str) -> dict[str, Any]:
    return {key: value for key, value in CONTENT.items() if key != field}


def make_zip(
    folder: Path,
    *extra: tuple[str, bytes],
    content: object = CONTENT,
    media: bytes | None = PNG,
    compression: int = zipfile.ZIP_DEFLATED,
) -> Path:
    file = folder / "task.zip"
    entries = [] if content is None else [("task.json", json.dumps(content).encode())]
    if media is not None:
        entries.append(("map.png", media))
    with warnings.catch_warnings(), zipfile.ZipFile(file, "w", compression) as archive:
        warnings.simplefilter("ignore")  # Python warns about repeated names.
        for name, data in [*entries, *extra]:
            archive.writestr(name, data)
    return file


def test_reads_task_and_media(tmp_path: Path) -> None:
    file = make_zip(tmp_path)

    task, media = read_task(file)

    assert task == Task.model_validate(CONTENT)
    assert media == {"map.png": PNG}
    assert read_media(file, "map.png") == PNG


def test_media_of_the_explanation_is_listed(tmp_path: Path) -> None:
    step = {"blocks": [CONTENT["question"][0] | {"path": "steps/one.png"}]}
    content = CONTENT | {"explanation": [step]}

    task, _ = read_task(make_zip(tmp_path, ("steps/one.png", PNG), content=content))

    assert task.media == {"map.png", "steps/one.png"}


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"content": None}, "task.json is missing"),
        ({"media": None}, "missing media files"),
        ({"media": b"<svg onload='alert(1)'/>"}, "doesn't match its extension"),
        ({"content": without("modified")}, "modified"),
        ({"content": without("format_version")}, "None isn't supported"),
        ({"content": CONTENT | {"format_version": 2}}, "2 isn't supported"),
        ({"content": CONTENT | {"format_version": 0}}, "0 isn't supported"),
        ({"content": CONTENT | {"format_version": True}}, "True isn't supported"),
        ({"content": []}, "must hold an object"),
        ({"compression": zipfile.ZIP_BZIP2}, "unsupported compression"),
    ],
)
def test_rejects_file(tmp_path: Path, changes: dict[str, Any], message: str) -> None:
    with pytest.raises(TaskFileError, match=message):
        read_task(make_zip(tmp_path, **changes))


@pytest.mark.parametrize(
    "name",
    ["extra.png", "notes.txt", "folder/", "../out.png", "/etc/out.png", "..\\out.png"],
)
def test_rejects_unlisted_file(tmp_path: Path, name: str) -> None:
    with pytest.raises(TaskFileError, match="no block uses"):
        read_task(make_zip(tmp_path, (name, b"")))


@pytest.mark.parametrize("path", ["../map.png", "/map.png", "a/../../map.png"])
def test_rejects_listed_path_outside_the_zip(tmp_path: Path, path: str) -> None:
    image = CONTENT["question"][0] | {"path": path}
    content = CONTENT | {"question": [image, CONTENT["question"][1]]}

    with pytest.raises(TaskFileError, match="path"):
        read_task(make_zip(tmp_path, (path, PNG), content=content, media=None))


def test_rejects_repeated_name(tmp_path: Path) -> None:
    with pytest.raises(TaskFileError, match="same name"):
        read_task(make_zip(tmp_path, ("map.png", PNG)))


def test_rejects_too_many_files(tmp_path: Path) -> None:
    extra = [(f"{number}.png", PNG) for number in range(task_file.MAX_FILES)]

    with pytest.raises(TaskFileError, match="more than 50 files"):
        read_task(make_zip(tmp_path, *extra))


def test_rejects_large_content(tmp_path: Path) -> None:
    large = PNG + bytes(task_file.MAX_UNPACKED_BYTES)

    with pytest.raises(TaskFileError, match="when unpacked"):
        read_task(make_zip(tmp_path, media=large))


def test_rejects_entry_that_lies_about_its_size(tmp_path: Path) -> None:
    file = make_zip(tmp_path, media=PNG + bytes(1_000_000))
    size = struct.pack("<I", len(PNG) + 1_000_000)
    data = file.read_bytes()
    assert data.count(size) == 2
    file.write_bytes(data.replace(size, struct.pack("<I", len(PNG))))

    with pytest.raises(TaskFileError, match="not a readable zip"):
        read_task(file)


def test_rejects_other_files(tmp_path: Path) -> None:
    file = tmp_path / "task.zip"
    file.write_bytes(b"not a zip")

    with pytest.raises(TaskFileError, match="not a readable zip"):
        read_task(file)


def test_rejects_two_tasks_with_one_id(tmp_path: Path) -> None:
    file = make_zip(tmp_path)
    file.with_name("other.zip").write_bytes(file.read_bytes())

    with pytest.raises(TaskFileError, match="another task has the id 't'"):
        load_tasks(tmp_path)


def test_modified_changes_only_with_the_content(tmp_path: Path) -> None:
    file = make_zip(tmp_path)

    assert write_task(file, CONTENT, {"map.png": PNG}).modified == OLD
    same_bytes = file.read_bytes()
    assert write_task(file, without("modified"), {"map.png": PNG}).modified == OLD
    assert file.read_bytes() == same_bytes

    assert write_task(file, CONTENT, {"map.png": PNG + b"!"}).modified > OLD


def test_modified_changes_with_the_text(tmp_path: Path) -> None:
    file = make_zip(tmp_path)

    task = write_task(file, CONTENT | {"title": "New"}, {"map.png": PNG})

    assert task.modified > OLD
    assert read_task(file)[0] == task


def test_failed_write_keeps_the_old_file(tmp_path: Path) -> None:
    file = make_zip(tmp_path)
    before = file.read_bytes()

    with pytest.raises(TaskFileError):
        write_task(file, CONTENT, {"map.png": b"not a picture"})

    assert file.read_bytes() == before
    assert list(tmp_path.iterdir()) == [file]


def test_upgrades_one_version_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(task_file, "FORMAT_VERSION", 3)
    monkeypatch.setitem(task_file.UPGRADES, 1, lambda old: old | {"steps": [1]})
    monkeypatch.setitem(
        task_file.UPGRADES, 2, lambda old: old | {"steps": [*old["steps"], 2]}
    )

    assert task_file.upgrade({"format_version": 1}) == {
        "format_version": 3,
        "steps": [1, 2],
    }


def test_every_older_version_can_be_upgraded() -> None:
    assert set(task_file.UPGRADES) == set(range(1, FORMAT_VERSION))


def test_tool_assembles_and_checks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "folder"
    folder.mkdir()
    (folder / "task.json").write_text(json.dumps(without("modified")), "utf-8")
    file = tmp_path / "t.zip"

    assert main(["assemble", str(folder), str(file)]) == 1
    assert "missing media files" in capsys.readouterr().err
    (folder / "map.png").write_bytes(PNG)
    assert main(["assemble", str(folder), str(file)]) == 0
    assert main(["check", str(file)]) == 0
    assert "t, 1 marks" in capsys.readouterr().out


def test_schema_file_is_up_to_date() -> None:
    assert (DOCS / "task-format.schema.json").read_text("utf-8") == schema()


def test_example_in_the_specification_is_valid() -> None:
    text = (DOCS / "task-format.md").read_text("utf-8")
    examples = re.findall(r"```json\n(.*?)```", text, re.DOTALL)

    task = Task.model_validate_json(examples[0])

    assert len(task.answers) == 2
    assert task.explanation
