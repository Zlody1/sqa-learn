"""Reads and writes task files: a zip with a `task.json` and the media its blocks show.

Nothing is ever unpacked to disk.
"""

import io
import json
import zipfile
import zlib
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from pydantic_core import from_json

from app.tasks import FORMAT_VERSION, Task

TASK_JSON = "task.json"
MAX_FILES = 50
MAX_UNPACKED_BYTES = 20 * 1024 * 1024
MAX_TASK_JSON_BYTES = 1024 * 1024

MEDIA_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp"}

# UPGRADES[n] turns the content of a version n `task.json` into version n + 1.
UPGRADES: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {}


class TaskFileError(ValueError):
    pass


def media_type(name: str) -> str:
    kind = MEDIA_TYPES.get(Path(name).suffix)
    if kind is None:
        raise TaskFileError(f"{name!r} isn't an allowed media type")
    return kind


def _check_media(name: str, data: bytes) -> None:
    """The content has to be what the extension says, as browsers are told the type."""
    match media_type(name):
        case "image/png":
            valid = data.startswith(b"\x89PNG\r\n\x1a\n")
        case "image/jpeg":
            valid = data.startswith(b"\xff\xd8\xff")
        case "image/webp":
            valid = data[:4] == b"RIFF" and data[8:12] == b"WEBP"
        case _:
            valid = False
    if not valid:
        raise TaskFileError(f"the content of {name!r} doesn't match its extension")


def upgrade(content: dict[str, Any]) -> dict[str, Any]:
    """Bring older content to the current version, one version at a time."""
    version = content.get("format_version")
    if type(version) is not int or not 1 <= version <= FORMAT_VERSION:
        raise TaskFileError(f"format version {version!r} isn't supported")
    for step in range(version, FORMAT_VERSION):
        content = UPGRADES[step](content) | {"format_version": step + 1}
    return content


def parse_content(data: bytes) -> dict[str, Any]:
    try:
        content = from_json(data, allow_inf_nan=False)
    except ValueError as error:
        raise TaskFileError(f"{TASK_JSON} isn't valid JSON: {error}") from error
    if not isinstance(content, dict):
        raise TaskFileError(f"{TASK_JSON} must hold an object")
    return upgrade(content)


def _validate(content: dict[str, Any]) -> Task:
    try:
        return Task.model_validate(content)
    except ValidationError as error:
        raise TaskFileError(f"{TASK_JSON} is invalid: {error}") from error


def _read_entry(archive: zipfile.ZipFile, info: zipfile.ZipInfo) -> bytes:
    # Asking for a size keeps an entry that lies about its size from filling the memory.
    with archive.open(info) as entry:
        data = entry.read(info.file_size + 1)
    if len(data) != info.file_size:
        raise TaskFileError(f"{info.filename!r} doesn't have the size it states")
    return data


def _check_limits(entries: list[zipfile.ZipInfo]) -> None:
    if len(entries) > MAX_FILES:
        raise TaskFileError(f"more than {MAX_FILES} files")
    if sum(info.file_size for info in entries) > MAX_UNPACKED_BYTES:
        raise TaskFileError(f"more than {MAX_UNPACKED_BYTES} bytes when unpacked")
    if len({info.filename for info in entries}) != len(entries):
        raise TaskFileError("two files have the same name")
    for info in entries:
        if info.flag_bits & 0x1:
            raise TaskFileError(f"{info.filename!r} is encrypted")
        # The other methods can't be unpacked in limited steps.
        if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            raise TaskFileError(f"{info.filename!r} uses unsupported compression")


def _check_names(task: Task, names: set[str]) -> None:
    """Listed paths can't leave the zip, so neither can a file that has to be listed."""
    if missing := task.media - names:
        raise TaskFileError(f"missing media files: {sorted(missing)}")
    if unlisted := names - task.media:
        raise TaskFileError(f"files that no block uses: {sorted(unlisted)}")


def read_task(file: Path) -> tuple[Task, dict[str, bytes]]:
    """Validate a whole task file and return its task and media."""
    try:
        if file.stat().st_size > MAX_UNPACKED_BYTES:
            raise TaskFileError(f"the zip is over {MAX_UNPACKED_BYTES} bytes")
        with zipfile.ZipFile(file) as archive:
            entries = archive.infolist()
            _check_limits(entries)
            by_name = {info.filename: info for info in entries}
            task_info = by_name.pop(TASK_JSON, None)
            if task_info is None:
                raise TaskFileError(f"{TASK_JSON} is missing")
            if task_info.file_size > MAX_TASK_JSON_BYTES:
                raise TaskFileError(f"{TASK_JSON} is over {MAX_TASK_JSON_BYTES} bytes")
            task = _validate(parse_content(_read_entry(archive, task_info)))
            _check_names(task, set(by_name))
            media = {name: _read_entry(archive, by_name[name]) for name in by_name}
        for name, data in media.items():
            _check_media(name, data)
    except TaskFileError as error:
        raise TaskFileError(f"{file.name}: {error}") from error
    except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError) as error:
        raise TaskFileError(f"{file.name}: not a readable zip: {error}") from error
    return task, media


def read_media(file: Path, name: str) -> bytes:
    """Read one media file from a task file that `read_task` has accepted."""
    with zipfile.ZipFile(file) as archive:
        return _read_entry(archive, archive.getinfo(name))


def write_task(
    file: Path, content: Mapping[str, Any], media: Mapping[str, bytes]
) -> Task:
    """Write a task file, setting `modified` only if it differs from the file there."""
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    task = _validate({**content, "modified": now})
    _check_names(task, set(media))
    if file.exists():
        old_task, old_media = read_task(file)
        unchanged = task.model_copy(update={"modified": old_task.modified})
        if unchanged == old_task and media == old_media:
            task = unchanged

    text = json.dumps(
        task.model_dump(mode="json", exclude_defaults=True),
        ensure_ascii=False,
        indent=2,
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in [(TASK_JSON, text.encode()), *sorted(media.items())]:
            # A fixed date and order, so the same task always gives the same bytes.
            info = zipfile.ZipInfo(name)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, data)

    # Check the result before it replaces a file that works.
    draft = file.with_name(f"{file.name}.tmp")
    try:
        draft.write_bytes(buffer.getvalue())
        read_task(draft)
        draft.replace(file)
    finally:
        draft.unlink(missing_ok=True)
    return task
