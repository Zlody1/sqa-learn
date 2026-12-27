"""Command line tool for task files; `docs/task-format.md` shows how to use it."""

import argparse
import json
import sys
from pathlib import Path

from app.task_file import TASK_JSON, TaskFileError, parse_content, read_task, write_task
from app.tasks import Task


def schema() -> str:
    return json.dumps(Task.model_json_schema(), indent=2) + "\n"


def assemble(folder: Path, file: Path) -> Task:
    """Build a task file from a folder that holds `task.json` and the media."""
    source = folder / TASK_JSON
    if not source.is_file():
        raise TaskFileError(f"{source} is missing")
    media = {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file() and path != source
    }
    return write_task(file, parse_content(source.read_bytes()), media)


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.task_tool")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("assemble", help="build a task file from a folder")
    command.add_argument("folder", type=Path)
    command.add_argument("file", type=Path)
    command = commands.add_parser("check", help="validate task files")
    command.add_argument("files", type=Path, nargs="+")
    commands.add_parser("schema", help="print the JSON Schema of task.json")
    options = parser.parse_args(arguments)

    try:
        match options.command:
            case "assemble":
                task = assemble(options.folder, options.file)
                print(f"{options.file}: {task.id}, modified {task.modified}")
            case "check":
                for file in options.files:
                    task, _ = read_task(file)
                    print(f"{file}: {task.id}, {task.marks} marks")
            case "schema":
                print(schema(), end="")
    except (TaskFileError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
