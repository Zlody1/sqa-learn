"""The tasks in a folder of task files, kept up to date while the server runs.

Media stay in the zip files and are read when they are requested, to save memory.
"""

import logging
import threading
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from app.task_file import TaskFileError, read_media, read_task
from app.tasks import Task

logger = logging.getLogger(__name__)

# Changes whenever a file is replaced or written to.
type Signature = tuple[int, int, int]


@dataclass(frozen=True)
class StoredTask:
    file: Path
    task: Task

    def media(self, path: str) -> bytes | None:
        if path not in self.task.media:
            return None
        try:
            return read_media(self.file, path)
        except OSError, KeyError, zipfile.BadZipFile, TaskFileError:
            # The file changed since the task was looked up.
            logger.exception("Can't read %s from %s", path, self.file.name)
            return None


def _task_order(path: Path) -> tuple[int, str]:
    prefix = path.stem.split("-", 1)[0]
    return (int(prefix), path.name) if prefix.isdecimal() else (0, path.name)


def _signature(file: Path) -> Signature | None:
    try:
        stat = file.stat()
    except FileNotFoundError:  # removed since the folder was listed
        return None
    return stat.st_mtime_ns, stat.st_size, stat.st_ino


def _read(file: Path) -> Task | None:
    """One bad file only makes its own task unavailable."""
    try:
        return read_task(file)[0]
    except (TaskFileError, OSError) as error:
        logger.error("Task file skipped: %s", error)
        return None


class TaskStore:
    def __init__(self, folder: Path) -> None:
        self._folder = folder
        self._lock = threading.Lock()
        self._signatures: dict[Path, Signature] = {}
        self._read_files: dict[Path, Task | None] = {}
        self._tasks: dict[str, StoredTask] = {}
        logger.info("Reading tasks from %s", folder)
        self.tasks()

    def tasks(self) -> Mapping[str, StoredTask]:
        """All tasks by id, after reading the files that changed since the last call."""
        with self._lock:
            files = [file for file in self._folder.iterdir() if file.suffix == ".zip"]
            signatures = {
                file: signature
                for file in sorted(files, key=_task_order)
                if (signature := _signature(file)) is not None
            }
            if signatures != self._signatures:
                self._read_files = {
                    file: self._read_files[file]
                    if self._signatures.get(file) == signature
                    else _read(file)
                    for file, signature in signatures.items()
                }
                self._signatures = signatures
                self._tasks = self._by_id()
            return self._tasks

    def _by_id(self) -> dict[str, StoredTask]:
        tasks: dict[str, StoredTask] = {}
        for file, task in self._read_files.items():
            if task is None:
                continue
            if task.id in tasks:
                logger.error(
                    "Task file skipped: %s has the same id as %s, %r",
                    file.name,
                    tasks[task.id].file.name,
                    task.id,
                )
                continue
            tasks[task.id] = StoredTask(file, task)
        return tasks
