from typing import Annotated, Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field

from app.access_log import hide_health_checks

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
