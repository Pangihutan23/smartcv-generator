"""Authenticate, load the selected snapshots, and stream local matching stages."""

import json
from collections.abc import AsyncIterator, Generator
from contextlib import closing
from functools import lru_cache
from threading import BoundedSemaphore

from anyio import CancelScope, fail_after
from fastapi import APIRouter, Request, Response
from pydantic import ValidationError
from starlette.concurrency import iterate_in_threadpool, run_in_threadpool
from starlette.requests import ClientDisconnect
from starlette.responses import StreamingResponse

from app.api.deps import CurrentUserID, DatabaseSession, require_json_content
from app.core.exceptions import ApplicationError, error_response
from app.schemas.matching import AnalyzeCV, CompareCVs, MatchingJob
from app.services.cv_matching import load_candidates
from apps.ml.hybrid_matching.registry import load_version
from apps.ml.hybrid_matching.service import Candidate, HybridService
from apps.ml.settings import PipelineError

router = APIRouter(prefix="/ai/matching", tags=["hybrid matching"])
SLOTS = BoundedSemaphore(1)
BODY_LIMIT = 128 * 1024
HEADERS = {"Cache-Control": "no-store"}
NDJSON = "application/x-ndjson"


class MatchUnavailable(ApplicationError):
    status = 503
    code = "matching_unavailable"
    message = "The local matching model is unavailable. Complete the local model setup and retry."


class MatchBusy(ApplicationError):
    status = 429
    code = "matching_busy"
    message = "The local matching engine is busy. Try again shortly."


class InvalidJob(ApplicationError):
    status = 422
    code = "invalid_matching_request"
    message = "Select available CVs and enter a job description of up to 12,000 characters."


class JobTooLarge(ApplicationError):
    status = 413
    code = "matching_input_too_large"
    message = "The matching request exceeds its size limit."


@lru_cache(maxsize=1)
def engine() -> HybridService:
    return HybridService.from_local_artifacts()


@router.get("/models")
def model_status(_: CurrentUserID, response: Response) -> dict:
    response.headers.update(HEADERS)
    try:
        version, config = load_version("active")
    except (PipelineError, OSError, ValueError, KeyError):
        return {"available": False, "methods": []}
    spec = config.models[version["selected_semantic"]]
    return {
        "available": True,
        "version": version["version"],
        "methods": ["semantic", "skill", "lexical", "structured", "hybrid"],
        "semantic_model": {
            "name": spec.repository,
            "revision": spec.revision,
            "dimension": spec.dimension,
            "device": "cpu",
            "license": spec.license,
            "languages": spec.languages,
        },
    }


async def read_request[T: MatchingJob](request: Request, model: type[T]) -> T:
    length = request.headers.get("content-length", "")
    if length.isdecimal() and int(length) > BODY_LIMIT:
        raise JobTooLarge
    require_json_content(request)
    data = bytearray()
    try:
        with fail_after(20):
            async for chunk in request.stream():
                if len(chunk) + len(data) > BODY_LIMIT:
                    raise JobTooLarge
                data.extend(chunk)
        return model.model_validate_json(data)
    except (ValidationError, TimeoutError, ClientDisconnect):
        raise InvalidJob from None


def matching_steps(
    candidates: list[Candidate],
    job: MatchingJob,
) -> Generator[str | dict, None, None]:
    if not SLOTS.acquire(blocking=False):
        raise MatchBusy
    try:
        yield "loading_cv"
        yield from engine().analyze(
            candidates,
            job.job_title,
            job.job_description,
            job.required_skills,
            job.optional_skills,
        )
    except (PipelineError, OSError, ValueError, RuntimeError, KeyError, ImportError):
        raise MatchUnavailable from None
    finally:
        SLOTS.release()


async def streaming(steps: Generator[str | dict, None, None]) -> AsyncIterator[bytes]:
    try:
        async for step in iterate_in_threadpool(steps):
            event = {"stage": step} if isinstance(step, str) else {"result": step}
            yield (json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n").encode()
    except ApplicationError as error:
        event = {"error": {"code": error.code, "message": error.message}}
        yield (json.dumps(event) + "\n").encode()
    finally:
        with CancelScope(shield=True):
            await run_in_threadpool(steps.close)


def resolve(steps: Generator[str | dict, None, None]) -> dict:
    with closing(steps):
        for step in steps:
            if isinstance(step, dict):
                return step
    raise MatchUnavailable


async def respond(
    request: Request, response: Response, candidates: list[Candidate], job: MatchingJob
):
    steps = matching_steps(candidates, job)
    if NDJSON in request.headers.get("accept", ""):
        return StreamingResponse(streaming(steps), media_type=NDJSON, headers=HEADERS)
    try:
        result = await run_in_threadpool(resolve, steps)
    except ApplicationError as error:
        return error_response(error.status, error.code, error.message, HEADERS)
    finally:
        steps.close()
    response.headers.update(HEADERS)
    return result


def json_input(model: type[MatchingJob]) -> dict:
    return {
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {"schema": model.model_json_schema()},
            },
        }
    }


@router.post("/analyze", openapi_extra=json_input(AnalyzeCV))
async def analyze(request: Request, response: Response, db: DatabaseSession, owner: CurrentUserID):
    job = await read_request(request, AnalyzeCV)
    candidates = await run_in_threadpool(load_candidates, db, owner, (job.cv_id,))
    return await respond(request, response, candidates, job)


@router.post("/compare-cvs", openapi_extra=json_input(CompareCVs))
async def compare(request: Request, response: Response, db: DatabaseSession, owner: CurrentUserID):
    job = await read_request(request, CompareCVs)
    candidates = await run_in_threadpool(load_candidates, db, owner, job.selected_cv_ids)
    return await respond(request, response, candidates, job)
