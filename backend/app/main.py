from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

from app.access_log import hide_health_checks
from app.samples import SAMPLE_TASKS, StoredTask
from app.task_file import media_type, read_media
from app.tasks import TaskQuestion, TaskSummary

hide_health_checks()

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
    stored = SAMPLE_TASKS.get(task_id)
    if stored is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return stored


@app.get("/api/tasks")
async def list_tasks() -> list[TaskSummary]:
    return [
        TaskSummary(
            id=stored.task.id,
            title=stored.task.title,
            subject=stored.task.subject,
            level=stored.task.level,
        )
        for stored in SAMPLE_TASKS.values()
    ]


@app.get("/api/tasks/{task_id}", responses={404: {"description": "Task not found"}})
async def get_task(task_id: str) -> TaskQuestion:
    task = find_task(task_id).task
    return TaskQuestion(
        id=task.id,
        title=task.title,
        subject=task.subject,
        level=task.level,
        blocks=task.question,
    )


@app.get(
    "/api/tasks/{task_id}/media/{path:path}",
    response_class=Response,
    responses={
        200: {"description": "The media file", "content": {"image/*": {}}},
        404: {"description": "Task or media file not found"},
    },
)
def get_media(task_id: str, path: str) -> Response:
    stored = find_task(task_id)
    if path not in stored.task.media:
        raise HTTPException(status_code=404, detail="Media file not found")
    return Response(
        read_media(stored.file, path),
        media_type=media_type(path),
        headers={
            "Cache-Control": "public, max-age=3600",
            "X-Content-Type-Options": "nosniff",
        },
    )
