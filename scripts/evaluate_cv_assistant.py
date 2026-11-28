"""Run synthetic end-to-end provider probes. No database or real CV is used."""

import argparse
import asyncio
import sys
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from anyio import CapacityLimiter

CASES = (
    ("id_summary", "summary", "id", "Saya menguji aplikasi dengan Python."),
    ("en_grammar", "grammar", "en", "built a Python and SQL reporting pipeline"),
    ("id_to_en", "translation", "en", "Saya membantu membuat laporan dengan Python."),
    ("en_to_id", "translation", "id", "I tested an application with Python."),
    ("project", "project", "en", "Built a Python and SQL reporting pipeline."),
)


async def evaluate():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps/api"))
    from app.api.v1.endpoints.assistant import writing_events
    from app.core.config import Settings
    from app.core.exceptions import ApplicationError
    from app.schemas.assistant import Generate
    from app.services.assistant_provider import configured_provider
    from app.services.assistant_state import AssistantState

    provider = configured_provider(Settings())
    if provider is None or not provider.external:
        print("Configured external provider unavailable.")
        return 1
    state, slots = AssistantState(), CapacityLimiter(2)
    print(f"Provider: {provider.name} / {provider.model}")
    failures = 0
    for case, feature, language, text in CASES:
        user, session, cv, item = (uuid4() for _ in range(4))
        snapshot = {
            "id": cv,
            "personal_details_snapshot": {},
            "sections": [
                {"id": uuid4(), "section_type": "summary", "title": "Summary", "items": []},
                {
                    "id": uuid4(),
                    "section_type": "repository",
                    "title": "Project",
                    "settings": {"category": "projects"},
                    "items": [
                        {
                            "id": item,
                            "source_category": "projects",
                            "display_override": {},
                            "content_snapshot": {"title": "", "text": text, "fields": []},
                        }
                    ],
                },
            ],
        }
        data = Generate(
            cv_id=cv,
            expected_revision=1,
            item_id=None if feature == "summary" else item,
            feature=feature,
            language=language,
            consent=True,
        )
        start, first, result = perf_counter(), None, None
        try:
            async for event in writing_events(
                state, slots, (user, session, cv), snapshot, data, provider
            ):
                if event == "provider_streaming" and first is None:
                    first = round(perf_counter() - start, 2)
                if isinstance(event, dict):
                    result = event
        except ApplicationError as error:
            failures += 1
            print(f"{case}: {error.code} elapsed={perf_counter() - start:.2f}s")
            continue
        if result is None:
            failures += 1
            print(f"{case}: missing_result")
            continue
        print(
            f"{case}: first_chunk={first}s elapsed={perf_counter() - start:.2f}s "
            f"drafts={len(result['suggestions'])} withheld={result['blocked']} "
            f"questions={len(result['questions'])} usage={result.get('usage')}"
        )
        for draft in result["suggestions"]:
            print(f"  {draft['text']}")
    return int(bool(failures))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Send only these synthetic fixtures.")
    if not parser.parse_args().live:
        parser.error("Pass --live to send synthetic text to the configured provider.")
    raise SystemExit(asyncio.run(evaluate()))
