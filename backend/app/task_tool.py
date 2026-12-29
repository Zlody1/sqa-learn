"""Command line tool for task files and whole past papers.

`docs/task-format.md` and `docs/past-papers.md` show how to use it.
"""

import argparse
import json
import sys
from pathlib import Path

from app.paper import PaperError, add_paper, read_paper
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


def check_paper(folder: Path) -> None:
    paper = read_paper(folder)
    marks = paper.outline.question_paper.total_marks
    print(f"{folder}: {len(paper.tasks)} tasks, {marks} marks, no problems found")
    print("Now compare every question with its answer. To add the paper after that:")
    print(f"  add-paper {folder} <tasks folder> --reviewed {paper.review_code}")


def add_reviewed_paper(folder: Path, tasks: Path, reviewed: str) -> None:
    paper = read_paper(folder)
    if reviewed != paper.review_code:
        raise PaperError(
            ["this isn't the version that was reviewed; run check-paper again"]
        )
    if not tasks.is_dir():
        raise PaperError([f"{tasks} isn't a folder"])
    add_paper(paper, tasks)
    print(f"Added {len(paper.tasks)} tasks to {tasks}")


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.task_tool")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("assemble", help="build a task file from a folder")
    command.add_argument("folder", type=Path)
    command.add_argument("file", type=Path)
    command = commands.add_parser("check", help="validate task files")
    command.add_argument("files", type=Path, nargs="+")
    commands.add_parser("schema", help="print the JSON Schema of task.json")
    command = commands.add_parser(
        "check-paper", help="compare a paper's tasks with both documents"
    )
    command.add_argument("folder", type=Path)
    command = commands.add_parser(
        "add-paper", help="add a reviewed paper to a tasks folder"
    )
    command.add_argument("folder", type=Path)
    command.add_argument("tasks", type=Path)
    command.add_argument("--reviewed", required=True, help="code from check-paper")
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
            case "check-paper":
                check_paper(options.folder)
            case "add-paper":
                add_reviewed_paper(options.folder, options.tasks, options.reviewed)
            case "schema":
                print(schema(), end="")
    except PaperError as error:
        for problem in error.problems:
            print(f"Problem: {problem}", file=sys.stderr)
        return 1
    except (TaskFileError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
