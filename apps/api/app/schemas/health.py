from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class AppInfo(HealthResponse):
    name: str
    version: str


class DependencyStatus(HealthResponse):
    database: Literal["ok"] = "ok"
    vector: Literal["ok"] = "ok"


class VectorHealth(HealthResponse):
    version: str
    cosine_distance: float


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody
