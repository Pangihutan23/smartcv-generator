"""Authenticated writing, explicit approval and recovery for one saved CV."""

import json
from collections.abc import AsyncIterator
from contextlib import aclosing
from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from anyio import CapacityLimiter, WouldBlock, fail_after
from fastapi import APIRouter, Query, Request, Response
from fastapi.encoders import jsonable_encoder
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect
from starlette.responses import StreamingResponse

from app.api.deps import AppSettings, Claims, CurrentUserID, DatabaseSession, require_json_content
from app.api.v1.endpoints.matching import NDJSON, matching_steps, resolve
from app.core.exceptions import ApplicationError, error_response
from app.core.logging import log_failure
from app.schemas.assistant import Approval, Generate, Restore
from app.schemas.matching import MatchingJob
from app.services import cv_assistant as cv
from app.services.assistant_provider import (
    AssistantBusy,
    AssistantQuota,
    AssistantUnavailable,
    Provider,
    Usage,
    configured_provider,
    generate,
)
from app.services.assistant_state import AssistantState, Key
from app.services.cv_matching import from_snapshot
from apps.ml.llm_assistant.review import Redactor

router = APIRouter(prefix="/ai/assistant", tags=["CV writing assistant"])
HEADERS = {"Cache-Control": "no-store"}
BODY_LIMIT = 48_000


class InvalidInput(ApplicationError):
    status, code = 422, "assistant_input_invalid"
    message = "Enter valid writing options and a supported length of text."


class InputTooLarge(ApplicationError):
    status, code = 413, "assistant_input_too_large"
    message = "The assistant request exceeds its size limit."


def state_for(request: Request) -> AssistantState:
    return request.app.state.assistant_state


def slot_for(request: Request) -> CapacityLimiter:
    return request.app.state.assistant_slots


async def read_input(request: Request) -> Generate:
    length = request.headers.get("content-length", "")
    if length.isdecimal() and int(length) > BODY_LIMIT:
        raise InputTooLarge
    require_json_content(request)
    body = bytearray()
    try:
        with fail_after(15):
            async for block in request.stream():
                if len(body) + len(block) > BODY_LIMIT:
                    raise InputTooLarge
                body.extend(block)
        return Generate.model_validate_json(body)
    except (ValidationError, TimeoutError, ClientDisconnect):
        raise InvalidInput from None


@router.get("/config")
def config(owner: CurrentUserID, settings: AppSettings, response: Response):
    response.headers.update(HEADERS)
    provider = configured_provider(settings)
    return {
        "available": bool(provider),
        "provider": provider.name if provider else None,
        "model": provider.model if provider else None,
        "processing": ("external" if provider.external else "local") if provider else None,
        "streaming": bool(provider and provider.streaming),
        "draft_minutes": 20,
    }


@router.get("/cvs/{cv_id}")
def get_context(cv_id: UUID, owner: CurrentUserID, db: DatabaseSession, response: Response):
    response.headers.update(HEADERS)
    return cv.context(cv.current_snapshot(db, owner, cv_id))


def match(snapshot: dict, data: Generate, redactor: Redactor) -> dict:
    try:
        job = MatchingJob(
            job_title=data.job_title,
            job_description=data.job_description,
            required_skills=data.required_skills,
            optional_skills=data.optional_skills,
        )
        local = resolve(matching_steps([from_snapshot(snapshot)], job))
    except (ApplicationError, ValidationError):
        return {"available": False}
    skills = local["results"][0]["skills"]
    return {
        "available": True,
        "version": local["version"],
        "matched": [redactor.redact(x) for x in skills["matched_required"][:20]],
        "missing": [redactor.redact(x) for x in skills["missing_required"][:20]],
        "uncertain": [redactor.redact(x) for x in local["requirements"]["uncertain_required"][:20]],
    }


async def writing_events(
    state: AssistantState,
    slots: CapacityLimiter,
    key: Key,
    snapshot: dict,
    data: Generate,
    provider: Provider,
) -> AsyncIterator[str | dict]:
    try:
        slots.acquire_nowait()
    except WouldBlock:
        raise AssistantBusy from None
    current = None
    try:
        if provider.external:
            reason, wait = state.quota_delay()
            if wait:
                raise AssistantQuota(reason, wait)
        started = state.start(key, data.expected_revision)
        if started is None:
            raise AssistantBusy
        current, conversation = started
        redactor = Redactor(cv.personal_values(snapshot, provider.credential))
        prepared = cv.prepare(snapshot, data, redactor)
        _, _, _, original, target, sources, _ = prepared
        yield "preparing"
        matching = None
        if data.job_description:
            yield "matching"
            matching = await run_in_threadpool(match, snapshot, data, redactor)
        message = redactor.redact(data.message)
        # Retrying replaces the last response only when the message belongs to this conversation.
        if data.feature == "chat" and data.regenerate and len(conversation) >= 2:
            if conversation[-2]["content"] == cv.feedback(message, redactor):
                conversation = conversation[:-2]
        payload = {
            "language": data.language,
            "length": data.length,
            "style": data.style,
            "original": original,
            "target": target,
            "sources": sources,
            "job_title": redactor.redact(data.job_title),
            "job_description": redactor.redact(data.job_description),
            "matching": matching,
            "request": message,
            "conversation": [
                {**entry, "content": cv.feedback(entry["content"], redactor)}
                for entry in conversation
            ]
            if data.feature == "chat"
            else [],
        }
        usage = None
        async with aclosing(
            generate(provider, data.feature, json.dumps(payload, ensure_ascii=False))
        ) as steps:
            async for step in steps:
                if isinstance(step, str):
                    yield step
                    continue
                if isinstance(step, Usage):
                    usage = asdict(step)
                    continue
                result, pending = cv.process(step, data, prepared, redactor)
                if data.feature == "chat":
                    conversation += [
                        {"role": "user", "content": cv.feedback(message, redactor)},
                        {"role": "assistant", "content": result["reply"][:2000]},
                    ]
                    result["conversation"] = conversation[-8:]
                if not state.publish(
                    key, current, pending, conversation if data.feature == "chat" else None
                ):
                    raise cv.cv_service.CVConflict
                result.update(revision=data.expected_revision, matching=matching, usage=usage)
                yield result
    except AssistantQuota as error:
        if provider.external and current is not None:
            state.defer_provider(error.reason, error.retry_after)
        raise
    finally:
        if current is not None:
            state.finish(key)
        slots.release()


async def stream(events: AsyncIterator[str | dict]) -> AsyncIterator[bytes]:
    try:
        async with aclosing(events):
            async for event in events:
                payload = {"stage": event} if isinstance(event, str) else {"result": event}
                yield (json.dumps(jsonable_encoder(payload), ensure_ascii=False) + "\n").encode()
    except ApplicationError as exc:
        error = {"code": exc.code, "message": exc.message}
        if isinstance(exc, AssistantQuota):
            error["retry_after"] = exc.retry_after
        yield (json.dumps({"error": error}) + "\n").encode()
    except Exception as exc:  # noqa: BLE001 -- the HTTP response has already started
        log_failure("assistant_stream_error", exc)
        yield b'{"error":{"code":"internal_error","message":"The assistant request failed."}}\n'


@router.post(
    "/generate",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": Generate.model_json_schema()}},
        },
    },
)
async def create_drafts(
    request: Request,
    response: Response,
    owner: CurrentUserID,
    claims: Claims,
    db: DatabaseSession,
    settings: AppSettings,
):
    data = await read_input(request)
    snapshot = await run_in_threadpool(
        cv.current_snapshot, db, owner, data.cv_id, data.expected_revision
    )
    provider = configured_provider(settings)
    if provider is None:
        raise AssistantUnavailable
    if provider.external and not data.consent:
        raise cv.ConsentRequired
    key = (owner, claims.session_id, data.cv_id)
    events = writing_events(state_for(request), slot_for(request), key, snapshot, data, provider)
    if NDJSON in request.headers.get("accept", ""):
        return StreamingResponse(stream(events), media_type=NDJSON, headers=HEADERS)
    response.headers.update(HEADERS)
    try:
        async with aclosing(events):
            async for event in events:
                if isinstance(event, dict):
                    return event
    except AssistantQuota as error:
        return error_response(
            error.status, error.code, error.message,
            HEADERS | {"Retry-After": str(error.retry_after)},
        )
    raise AssistantUnavailable


@router.post("/cvs/{cv_id}/apply-suggestion")
def approve(
    cv_id: UUID,
    data: Approval,
    request: Request,
    response: Response,
    owner: CurrentUserID,
    claims: Claims,
    db: DatabaseSession,
):
    response.headers.update(HEADERS)
    return cv.approve(db, (owner, claims.session_id, cv_id), data, state_for(request))


@router.delete("/cvs/{cv_id}/suggestions/{suggestion_id}", status_code=204)
def reject(
    cv_id: UUID,
    suggestion_id: UUID,
    request: Request,
    owner: CurrentUserID,
    claims: Claims,
    db: DatabaseSession,
):
    cv.current_snapshot(db, owner, cv_id)
    state_for(request).discard((owner, claims.session_id, cv_id), suggestion_id)
    return Response(status_code=204, headers=HEADERS)


@router.delete("/cvs/{cv_id}/conversation", status_code=204)
def clear(cv_id: UUID, request: Request, owner: CurrentUserID, claims: Claims, db: DatabaseSession):
    cv.current_snapshot(db, owner, cv_id)
    state_for(request).clear((owner, claims.session_id, cv_id))
    return Response(status_code=204, headers=HEADERS)


@router.get("/cvs/{cv_id}/history")
def history(
    cv_id: UUID,
    owner: CurrentUserID,
    db: DatabaseSession,
    response: Response,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=30)] = 20,
):
    response.headers.update(HEADERS)
    return cv.list_history(db, owner, cv_id, offset=offset, limit=limit)


@router.post("/cvs/{cv_id}/history/{entry_id}/restore")
def restore(
    cv_id: UUID,
    entry_id: UUID,
    data: Restore,
    owner: CurrentUserID,
    db: DatabaseSession,
    response: Response,
):
    response.headers.update(HEADERS)
    return cv.restore(db, owner, cv_id, entry_id, data)
