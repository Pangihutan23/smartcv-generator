"""Bounded adapter using the chatbot's existing Gemini credentials read-only."""

import json
import re
from collections.abc import AsyncIterator
from contextlib import aclosing
from dataclasses import dataclass, field
from typing import Protocol
from urllib.parse import urlsplit

import httpx
from anyio import fail_after
from dotenv import dotenv_values
from pydantic import ValidationError

from app.core.config import Settings
from app.core.exceptions import ApplicationError
from app.services.resume_provider import provider_details
from apps.ml.llm_assistant.review import Draft, Feature, parse_draft, system_prompt

GOOGLE = "generativelanguage.googleapis.com"
LIMIT = 120_000


class AssistantUnavailable(ApplicationError):
    status, code = 503, "assistant_unavailable"
    message = "The existing writing provider is unavailable. Try again later."


class AssistantBusy(ApplicationError):
    status, code = 429, "assistant_busy"
    message = "The writing provider or SmartCV is busy. Try again shortly."


class AssistantTimeout(ApplicationError):
    status, code = 504, "assistant_timeout"
    message = "The writing provider did not respond in time."


class AssistantMalformed(ApplicationError):
    status, code = 502, "assistant_invalid_response"
    message = "The writing provider did not return a valid response. Try again."


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int


def token_usage(prompt: object, completion: object) -> Usage | None:
    if type(prompt) is int and type(completion) is int and prompt >= 0 and completion >= 0:
        return Usage(prompt, completion)
    return None


class Provider(Protocol):
    name: str
    model: str
    external: bool
    streaming: bool
    credential: str

    def generate(self, instructions: str, content: str) -> AsyncIterator[str | Usage]: ...


def gemini_schema() -> dict:
    schema = Draft.model_json_schema()
    definitions = schema.pop("$defs")

    def expand(value):
        if isinstance(value, list):
            return [expand(element) for element in value]
        if isinstance(value, dict):
            if "$ref" in value:
                return expand(definitions[value["$ref"].split("/")[-1]])
            allowed = {"type", "properties", "required", "items", "minItems", "maxItems"}
            return {
                k: {p: expand(spec) for p, spec in v.items()} if k == "properties" else expand(v)
                for k, v in value.items()
                if k in allowed
            }
        return value

    return expand(schema)


@dataclass(frozen=True)
class ChatProvider:
    name: str
    model: str
    endpoint: str
    credential: str = field(repr=False)
    external: bool = True
    streaming: bool = True
    timeout: float = 35

    async def generate(self, instructions: str, content: str) -> AsyncIterator[str | Usage]:
        if self.streaming:
            headers = {"x-goog-api-key": self.credential}
            payload = {
                "systemInstruction": {"parts": [{"text": instructions}]},
                "contents": [{"role": "user", "parts": [{"text": content}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "responseJsonSchema": gemini_schema(),
                    "maxOutputTokens": 3000,
                    "temperature": 0.2,
                },
            }
        else:
            headers = {"Authorization": f"Bearer {self.credential}"} if self.credential else {}
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": instructions},
                    {"role": "user", "content": content},
                ],
                "response_format": {"type": "json_object"},
                "max_tokens": 3000,
            }
        try:
            with fail_after(self.timeout):
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(self.timeout, connect=5), trust_env=False
                ) as client:
                    params = {"alt": "sse"} if self.streaming else None
                    async with client.stream(
                        "POST", self.endpoint, headers=headers, params=params, json=payload
                    ) as response:
                        if response.status_code == 429:
                            raise AssistantBusy
                        response.raise_for_status()
                        if self.streaming:
                            async for text in google_chunks(response):
                                yield text
                        else:
                            data = bytearray()
                            async for block in response.aiter_bytes():
                                data.extend(block)
                                if len(data) > LIMIT:
                                    raise AssistantMalformed
                            parsed = json.loads(data)
                            usage = parsed.get("usage") or {}
                            if stats := token_usage(
                                usage.get("prompt_tokens"), usage.get("completion_tokens")
                            ):
                                yield stats
                            yield parsed["choices"][0]["message"]["content"]
        except (httpx.TimeoutException, TimeoutError):
            raise AssistantTimeout from None
        except httpx.HTTPError:
            raise AssistantUnavailable from None
        except (ValueError, KeyError, TypeError, IndexError):
            raise AssistantMalformed from None


async def google_chunks(response: httpx.Response) -> AsyncIterator[str | Usage]:
    size = 0
    buffer = bytearray()
    async for block in response.aiter_bytes():
        size += len(block)
        if size > LIMIT:
            raise AssistantMalformed
        parts = block.split(b"\n")
        buffer.extend(parts[0])
        if len(parts) == 1:
            continue
        for line in (bytes(buffer), *parts[1:-1]):
            if not line.startswith(b"data:") or not line[5:].strip():
                continue
            data = json.loads(line[5:])
            usage = data.get("usageMetadata") or {}
            if stats := token_usage(
                usage.get("promptTokenCount"), usage.get("candidatesTokenCount")
            ):
                yield stats
            for candidate in data.get("candidates", []):
                for part in candidate.get("content", {}).get("parts", []):
                    if not part.get("thought") and isinstance(part.get("text"), str):
                        yield part["text"]
        buffer = bytearray(parts[-1])
    if buffer.strip():
        raise AssistantMalformed


def configured_provider(settings: Settings) -> Provider | None:
    model, base = settings.llm_model, settings.llm_base_url
    key = settings.llm_api_key.get_secret_value() if settings.llm_api_key else ""
    timeout = settings.assistant_timeout_seconds
    if settings.llm_existing_config_file and not any((model, base, key, settings.llm_provider)):
        try:
            with settings.llm_existing_config_file.open(encoding="utf-8-sig") as file:
                config = dotenv_values(stream=file, interpolate=False)
            model, base, key = (
                config.get("LLM_API_" + name) for name in ("MODEL", "BASE_URL", "KEY")
            )
        except (OSError, UnicodeError):
            return None
    if not model or not base or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,99}", model):
        return None
    try:
        url = urlsplit(base)
        native = (
            url.hostname == GOOGLE
            and url.scheme == "https"
            and url.port in (None, 443)
            and not (url.username or url.password or url.query or url.fragment)
        )
    except ValueError:
        return None
    if native and key:
        return ChatProvider(
            "Google Gemini",
            model,
            f"https://{GOOGLE}/v1beta/models/{model}:streamGenerateContent",
            key,
            timeout=timeout,
        )
    details = provider_details(settings)
    if details and not details[2]:
        return ChatProvider("Local", model, details[0], key or "", False, False, timeout)
    return None


async def generate(
    provider: Provider,
    feature: Feature,
    content: str,
) -> AsyncIterator[str | Draft | Usage]:
    for attempt in range(2):
        chunks, size = [], 0
        usage = None
        try:
            response = provider.generate(system_prompt(feature, retry=bool(attempt)), content)
            async with aclosing(response):
                async for chunk in response:
                    if isinstance(chunk, Usage):
                        usage = chunk
                        continue
                    if not isinstance(chunk, str):
                        raise AssistantMalformed
                    if chunk and not chunks and provider.streaming:
                        yield "provider_streaming"
                    size += len(chunk)
                    if size > LIMIT:
                        raise AssistantMalformed
                    chunks.append(chunk)
            draft = parse_draft("".join(chunks))
            if usage is not None:
                yield usage
            yield draft
            return
        except (ValueError, ValidationError, AssistantMalformed):
            if attempt:
                raise AssistantMalformed from None
            yield "repairing_response"
