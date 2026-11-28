"""Grounding, redaction and provider behavior with deterministic text fixtures."""

import json

import anyio
import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.services.assistant_provider import (
    AssistantMalformed,
    Usage,
    configured_provider,
    gemini_schema,
    generate,
    google_chunks,
)
from apps.ml.llm_assistant.review import Redactor, Rewrite, grounded, parse_draft


def draft(text, source="s1", quote="Membantu membuat laporan dengan Python."):
    return Rewrite(
        text=text,
        changes=[],
        explanation="Edited for clarity.",
        evidence=[{"source_id": source, "quote": quote}],
    )


@pytest.mark.parametrize(
    ("text", "passes"),
    [
        ("Membantu membuat laporan dengan Python.", True),
        ("Assisted with report creation using Python.", True),
        ("Memimpin pembuatan laporan dengan Python.", False),
        ("Membantu membuat 12 laporan dengan Python.", False),
        ("Membantu membuat laporan dengan Java.", False),
        ("Membantu membuat migrasi dengan Python.", False),
        ("Membantu membuat laporan dengan Python di Acme Labs.", False),
    ],
)
def test_claims_need_exact_evidence(text, passes):
    evidence = "Membantu membuat laporan dengan Python."
    assert (
        grounded(
            draft(text),
            {"s1": evidence},
            target="s1",
            original=evidence,
            faithful=True,
        )
        is passes
    )


def test_rejects_job_or_other_source_and_negation():
    text = "Did not use Python for reports."
    for rewrite, source in [
        (draft("Used Python for reports.", "s1", text), "s1"),
        (draft("Did not use Python.", "job", text), "s1"),
        (draft("Did not use Python.", "s2", text), "s1"),
        (draft("Did not use Python.", "s1", "did not use Python"), "s1"),
    ]:
        assert not grounded(
            rewrite,
            {"s1": text, "s2": text},
            target=source,
            original=text,
            faithful=True,
        )


def test_redaction_round_trip_and_wrong_field():
    redactor = Redactor(["Synthetic Example", "fixture-private-value"])
    original = "Synthetic Example; fake@example.org; +62 812 3456 7890; https://example.org."
    text = redactor.redact(original)
    assert "Example" not in text and "@example.org" not in text and "7890" not in text
    assert redactor.restore(text, original) == original
    assert redactor.restore(text, "another CV field") == text
    assert "fixture-private-value" not in redactor.redact("key fixture-private-value")


def test_schema_and_retry_never_expose_partial_response():
    assert "$ref" not in json.dumps(gemini_schema())
    valid = '{"reply":"Please clarify.","suggestions":[],"questions":[],"recommendations":[]}'
    assert parse_draft("\x60\x60\x60json\n" + valid + "\n\x60\x60\x60").reply == "Please clarify."
    with pytest.raises(ValidationError):
        parse_draft('{"reply":"Missing arrays."}')

    class Fixture:
        streaming = True
        count = 0

        async def generate(self, instructions, _content):
            self.count += 1
            if self.count % 2:
                yield "invalid"
            else:
                assert "malformed" in instructions
                yield valid

    async def check():
        events = [event async for event in generate(Fixture(), "chat", "{}")]
        assert events[:3] == ["provider_streaming", "repairing_response", "provider_streaming"]
        assert events[-1].reply == "Please clarify."
        broken = Fixture()
        broken.generate = permanently_malformed
        with pytest.raises(AssistantMalformed):
            _ = [event async for event in generate(broken, "chat", "{}")]

    async def permanently_malformed(_instructions, _content):
        yield '{"reply":"bad"}'

    anyio.run(check)


def test_sse_transport_handles_split_utf8_lines_and_hides_thoughts():
    class Blocks(httpx.AsyncByteStream):
        async def __aiter__(self):
            payload = (
                'data: {"candidates":[{"content":{"parts":[{"text":"é"},'
                '{"text":"private","thought":true}]}}],'
                '"usageMetadata":{"promptTokenCount":12,"candidatesTokenCount":5}}\r\n\r\n'
            ).encode()
            for block in payload:
                yield bytes([block])

    async def check():
        response = httpx.Response(200, stream=Blocks())
        assert [part async for part in google_chunks(response)] == [Usage(12, 5), "é"]

    anyio.run(check)


def test_config_reads_existing_credentials_without_exposing_them(tmp_path):
    path = tmp_path / "fixture.env"
    path.write_text(
        "LLM_API_KEY=synthetic-key\n"
        "LLM_API_MODEL=gemini-flash-lite-latest\n"
        "LLM_API_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai\n",
        encoding="utf-8",
    )
    settings = Settings(_env_file=None, llm_existing_config_file=path)
    provider = configured_provider(settings)
    assert provider and provider.external and provider.streaming
    assert "synthetic-key" not in repr(provider)
    incomplete = settings.model_copy(update={"llm_api_key": None, "llm_model": "broken"})
    assert configured_provider(incomplete) is None
    local = Settings(
        _env_file=None,
        llm_provider="local",
        llm_base_url="http://127.0.0.1:9000/v1",
        llm_model="configured-local-model",
    )
    fallback = configured_provider(local)
    assert fallback and not fallback.streaming and not fallback.external


def test_closing_generation_closes_provider_response():
    closed = []

    class Fixture:
        streaming = True

        async def generate(self, _instructions, _content):
            try:
                yield "{"
                await anyio.sleep_forever()
            finally:
                closed.append(True)

    async def check():
        events = generate(Fixture(), "chat", "{}")
        assert await anext(events) == "provider_streaming"
        await events.aclose()
        assert closed == [True]

    anyio.run(check)
