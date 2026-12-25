"""Original sample tasks, read and validated once at startup until there is a database."""

from pathlib import Path

from app.tasks import Task


def _task_order(path: Path) -> tuple[int, str]:
    prefix = path.stem.split("-", 1)[0]
    return (int(prefix), path.name) if prefix.isdigit() else (0, path.name)


def load_tasks(folder: Path) -> dict[str, Task]:
    tasks = [
        Task.model_validate_json(path.read_text(encoding="utf-8"))
        for path in sorted(folder.glob("*.json"), key=_task_order)
    ]
    return {task.id: task for task in tasks}


SAMPLE_TASKS = load_tasks(Path(__file__).parent / "sample_tasks")
