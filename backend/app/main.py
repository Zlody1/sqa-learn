from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.access_log import hide_health_checks
from app.samples import SAMPLE_TASKS
from app.tasks import Task, TaskSummary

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


@app.get("/api/tasks")
async def list_tasks() -> list[TaskSummary]:
    return [
        TaskSummary(
            id=task.id, title=task.title, subject=task.subject, level=task.level
        )
        for task in SAMPLE_TASKS.values()
    ]


@app.get("/api/tasks/{task_id}", responses={404: {"description": "Task not found"}})
async def get_task(task_id: str) -> Task:
    task = SAMPLE_TASKS.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task
