import hashlib
import os
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Header, HTTPException, Response
from pydantic import BaseModel, Field

from app.access_log import hide_health_checks
from app.task_file import media_type
from app.task_store import StoredTask, TaskStore
from app.tasks import TaskAnswers, TaskListItem, TaskQuestion

hide_health_checks()

# The containers set TASKS_DIR; without it, development uses the samples in the repository.
SAMPLE_TASKS = Path(__file__).parents[2] / "sample_tasks"
store = TaskStore(Path(os.environ.get("TASKS_DIR") or SAMPLE_TASKS))

app = FastAPI(
    title="SQA Learn API",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)


class EchoRequest(BaseModel):
    message: Annotated[str, Field(min_length=1, max_length=1000)]


class EchoResponse(BaseModel):
    message: str


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


@app.get("/api/health")
async def health() -> HealthResponse:
    return HealthResponse()


@app.post("/api/echo")
def echo(body: EchoRequest) -> EchoResponse:
    return EchoResponse(message=body.message)


def find_task(task_id: str) -> StoredTask:
    stored = store.tasks().get(task_id)
    if stored is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return stored


@app.get("/api/tasks")
def list_tasks() -> list[TaskListItem]:
    return [
        TaskListItem(
            id=stored.task.id,
            title=stored.task.title,
            subject=stored.task.subject,
            level=stored.task.level,
            topics=stored.task.topics,
            year=stored.task.year,
            paper=stored.task.paper,
            question_number=stored.task.question_number,
        )
        for stored in store.tasks().values()
    ]


@app.get("/api/tasks/{task_id}", responses={404: {"description": "Task not found"}})
def get_task(task_id: str) -> TaskQuestion:
    task = find_task(task_id).task
    return TaskQuestion(
        id=task.id,
        title=task.title,
        subject=task.subject,
        level=task.level,
        blocks=task.question,
        source=task.source if task.from_paper else None,
    )


@app.get(
    "/api/tasks/{task_id}/answers", responses={404: {"description": "Task not found"}}
)
def get_answers(task_id: str) -> TaskAnswers:
    return TaskAnswers(answers=find_task(task_id).task.answers)


@app.get(
    "/api/tasks/{task_id}/media/{path:path}",
    response_class=Response,
    responses={
        200: {"description": "The media file", "content": {"image/*": {}}},
        304: {"description": "The browser's copy is still right"},
        404: {"description": "Task or media file not found"},
    },
)
def get_media(
    task_id: str, path: str, if_none_match: Annotated[str, Header()] = ""
) -> Response:
    data = find_task(task_id).media(path)
    if data is None:
        raise HTTPException(status_code=404, detail="Media file not found")
    etag = f'"{hashlib.sha256(data).hexdigest()}"'
    headers = {
        # Browsers may keep the file, but ask each time whether it changed. Otherwise a
        # corrected task could show its new text with an old image.
        "Cache-Control": "no-cache",
        "ETag": etag,
        "X-Content-Type-Options": "nosniff",
    }
    if etag in if_none_match:
        return Response(status_code=304, headers=headers)
    return Response(data, media_type=media_type(path), headers=headers)
