"""Original sample tasks, read and validated once at startup until there is a database.

Media stay in the zip files and are read when they are requested, to save memory.
"""

from dataclasses import dataclass
from pathlib import Path

from app.task_file import TaskFileError, read_task
from app.tasks import Task


@dataclass(frozen=True)
class StoredTask:
    file: Path
    task: Task


def _task_order(path: Path) -> tuple[int, str]:
    prefix = path.stem.split("-", 1)[0]
    return (int(prefix), path.name) if prefix.isdigit() else (0, path.name)


def load_tasks(folder: Path) -> dict[str, StoredTask]:
    tasks: dict[str, StoredTask] = {}
    for file in sorted(folder.glob("*.zip"), key=_task_order):
        task, _ = read_task(file)
        if task.id in tasks:
            raise TaskFileError(f"{file.name}: another task has the id {task.id!r}")
        tasks[task.id] = StoredTask(file, task)
    return tasks


SAMPLE_TASKS = load_tasks(Path(__file__).parent / "sample_tasks")
