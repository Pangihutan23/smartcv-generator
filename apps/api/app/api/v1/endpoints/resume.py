"""Authenticated resume preview and transactional repository import."""

import json
from collections.abc import AsyncIterator, Generator
from contextlib import closing
from threading import BoundedSemaphore

from anyio import CancelScope, fail_after
from fastapi import APIRouter, Request, Response
from starlette.concurrency import iterate_in_threadpool, run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser
from starlette.responses import StreamingResponse

from app.api.deps import AppSettings, Claims, CurrentUserID, DatabaseSession, JWTSecret
from app.core.exceptions import error_response
from app.schemas.resume_import import ImportRequest, ImportSummary
from app.services.resume_import import bind_preview, import_approved
from app.services.resume_provider import provider, provider_details
from apps.ml.resume_parsing.documents import validate_upload
from apps.ml.resume_parsing.parser import parse_steps
from apps.ml.resume_parsing.schemas import ExtractionResult, Limits, ParseError

router = APIRouter(prefix="/ai/resume", tags=["resume parsing"])
PARSING_SLOTS = BoundedSemaphore(2)
UPLOAD_SLOTS = BoundedSemaphore(4)
NO_STORE = {"Cache-Control": "no-store"}
STREAM_TYPE = "application/x-ndjson"


def failure(error: ParseError) -> Response:
    return error_response(error.status, error.code, error.message, NO_STORE)


@router.get("/config")
def parser_config(settings: AppSettings, _: CurrentUserID) -> dict:
    details = provider_details(settings)
    return {
        "max_upload_bytes": settings.resume_upload_mb * 1024 * 1024,
        "max_pdf_pages": settings.resume_pdf_pages,
        "assisted": {"host": details[1], "external": details[2]} if details else None,
    }


async def read_upload(request: Request, limits: Limits) -> tuple[str, bytes, bool]:
    if request.headers.get("content-type", "").partition(";")[0].lower() != "multipart/form-data":
        raise ParseError("unsupported_format", "Upload a PDF or DOCX as multipart form data.", 415)
    limit = limits.upload_bytes + 16_384
    content_length = request.headers.get("content-length", "")
    if content_length.isdecimal() and int(content_length) > limit:
        raise ParseError("file_too_large", "The document exceeds the configured upload limit.", 413)
    bytes_read = 0

    async def bounded_stream():
        nonlocal bytes_read
        async for chunk in request.stream():
            bytes_read += len(chunk)
            if bytes_read > limit:
                raise MultiPartException("size")
            yield chunk

    parser = MultiPartParser(
        request.headers, bounded_stream(), max_files=1, max_fields=1, max_part_size=64
    )
    try:
        with fail_after(30):
            form = await parser.parse()
    except TimeoutError:
        raise ParseError("upload_timeout", "The document upload timed out.", 408) from None
    except MultiPartException as error:
        if error.message == "size":
            raise ParseError(
                "file_too_large", "The document exceeds the upload limit.", 413
            ) from None
        raise ParseError("invalid_upload", "Upload one document using the file field.") from None
    except ValueError:
        raise ParseError("invalid_upload", "The upload could not be read.") from None
    try:
        file = form.get("file")
        consent = form.get("llm_consent", "false")
        if (
            not isinstance(file, UploadFile)
            or consent not in ("true", "false")
            or len(form.getlist("file")) != 1
            or set(form) - {"file", "llm_consent"}
        ):
            raise ParseError(
                "invalid_upload", "Upload one document and choose a valid processing mode."
            )
        data = await file.read(limits.upload_bytes + 1)
        mime = (file.content_type or "").partition(";")[0].strip().lower()
        return validate_upload(file.filename or "", mime, data, limits), data, consent == "true"
    finally:
        await form.close()


def events(
    kind: str,
    data: bytes,
    limits: Limits,
    settings: AppSettings,
    consent: bool,
    user_id: CurrentUserID,
    claims: Claims,
    secret: JWTSecret,
) -> Generator[str | ExtractionResult, None, None]:
    if not PARSING_SLOTS.acquire(blocking=False):
        raise ParseError("parser_busy", "The resume parser is busy. Try again shortly.", 429)
    try:
        for step in parse_steps(
            kind,
            data,
            limits,
            settings.resume_timeout_seconds,
            provider(settings),
            consent=consent,
        ):
            if isinstance(step, ExtractionResult):
                bind_preview(step, user_id, claims.session_id, secret)
            yield step
    finally:
        PARSING_SLOTS.release()


async def stream_steps(
    steps: Generator[str | ExtractionResult, None, None],
) -> AsyncIterator[bytes]:
    try:
        async for step in iterate_in_threadpool(steps):
            payload = (
                {"stage": step}
                if isinstance(step, str)
                else {"result": step.model_dump(mode="json")}
            )
            yield (json.dumps(payload, ensure_ascii=False) + "\n").encode()
    except ParseError as error:
        yield (
            json.dumps({"error": {"code": error.code, "message": error.message}}) + "\n"
        ).encode()
    finally:
        with CancelScope(shield=True):
            await run_in_threadpool(steps.close)


def parse_preview(steps: Generator[str | ExtractionResult, None, None]) -> ExtractionResult:
    with closing(steps):
        for step in steps:
            if isinstance(step, ExtractionResult):
                return step
    raise ParseError("invalid_document", "No extraction result was produced.")


@router.post(
    "/parse",
    response_model=ExtractionResult,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["file"],
                        "properties": {
                            "file": {"type": "string", "format": "binary"},
                            "llm_consent": {"type": "boolean", "default": False},
                        },
                    }
                }
            },
        },
    },
)
async def parse_resume(
    request: Request,
    response: Response,
    settings: AppSettings,
    user_id: CurrentUserID,
    claims: Claims,
    secret: JWTSecret,
):
    limits = Limits(
        upload_bytes=settings.resume_upload_mb * 1024 * 1024,
        pdf_pages=settings.resume_pdf_pages,
        archive_bytes=settings.resume_archive_mb * 1024 * 1024,
        archive_entries=settings.resume_archive_entries,
    )
    if not UPLOAD_SLOTS.acquire(blocking=False):
        return failure(
            ParseError("parser_busy", "The resume parser is busy. Try again shortly.", 429)
        )
    try:
        kind, data, consent = await read_upload(request, limits)
    except ParseError as error:
        return failure(error)
    finally:
        UPLOAD_SLOTS.release()
    steps = events(kind, data, limits, settings, consent, user_id, claims, secret)
    if STREAM_TYPE in request.headers.get("accept", ""):
        return StreamingResponse(stream_steps(steps), media_type=STREAM_TYPE, headers=NO_STORE)
    try:
        result = await run_in_threadpool(parse_preview, steps)
    except ParseError as error:
        return failure(error)
    response.headers.update(NO_STORE)
    return result


@router.post("/import", response_model=ImportSummary)
def import_resume(
    payload: ImportRequest,
    db: DatabaseSession,
    user_id: CurrentUserID,
    claims: Claims,
    secret: JWTSecret,
    response: Response,
) -> ImportSummary:
    result = import_approved(db, user_id, claims.session_id, secret, payload)
    response.headers.update(NO_STORE)
    return result
