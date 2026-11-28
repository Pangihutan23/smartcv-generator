"""Orchestrate the local extraction stages for both JSON and streamed responses."""

import json
import os
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

from pydantic import ValidationError

from .entities import extract_entities
from .evidence import merge_results
from .llm import extract_with_llm
from .schemas import Document, ExtractionResult, Limits, ParseError
from .sections import detect_sections
from .skills import extract_skills, load_vocabulary

ROOT = Path(__file__).resolve().parents[3]


def subprocess_extract(kind: str, data: bytes, limits: Limits, timeout: float) -> Document:
    env = {
        name: value
        for name, value in os.environ.items()
        if name.upper() in {"SYSTEMROOT", "WINDIR", "PATH", "TMP", "TEMP", "TMPDIR"}
    }
    try:
        result = subprocess.run(
            [
                sys.executable,
                "-E",
                "-m",
                "apps.ml.resume_parsing.worker",
                kind,
                limits.model_dump_json(),
            ],
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            cwd=ROOT,
            timeout=timeout,
            check=True,
            env=env,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        output = json.loads(result.stdout)
        if "error" in output:
            raise ParseError(*output["error"])
        return Document.model_validate(output["document"])
    except subprocess.TimeoutExpired as error:
        raise ParseError("extraction_timeout", "Text extraction timed out.", 408) from error
    except (OSError, subprocess.CalledProcessError, KeyError, ValueError, ValidationError) as error:
        raise ParseError(
            "invalid_document", "Text could not be extracted from this document."
        ) from error


def parse_steps(
    kind: str,
    data: bytes,
    limits: Limits,
    timeout: float,
    llm_request: Callable[[str], str] | None = None,
    *,
    consent: bool = False,
) -> Iterator[str | ExtractionResult]:
    yield "extracting_text"
    document = subprocess_extract(kind, data, limits, timeout)
    yield "detecting_sections"
    lines, sections, language = detect_sections(document)
    if not lines:
        raise ParseError(
            "empty_document", "The document contains headings without readable entries."
        )
    yield "extracting_information"
    items = extract_entities(lines)
    yield "identifying_skills"
    vocabulary = load_vocabulary()
    items.extend(extract_skills(lines, vocabulary))
    warnings = list(document.warnings)
    if not vocabulary.aliases:
        warnings.append("The canonical CSV was unavailable. Local skill rules were used.")
    llm_status = "disabled"
    if consent:
        if not llm_request:
            llm_status = "unavailable"
            warnings.append("No assisted provider is configured. Review the local results.")
        else:
            yield "assisted_extraction"
            assisted, llm_status, notices = extract_with_llm(lines, vocabulary, llm_request)
            items.extend(assisted)
            warnings.extend(notices)
    yield "validating_results"
    merged, rejected = merge_results(document, items)
    if rejected:
        warnings.append(
            "Some suggestions were rejected because their source reference was invalid."
        )
    if len(merged) > 250:
        warnings.append("The preview is limited to the first 250 suggestions.")
    yield ExtractionResult(
        format=document.format,
        pages=document.pages,
        block_count=len(document.blocks),
        detected_language=language,
        sections=sections,
        items=merged[:250],
        warnings=warnings,
        llm_status=llm_status,
    )
