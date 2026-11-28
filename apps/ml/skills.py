"""Create a canonical vocabulary using exact normalization and reviewed aliases."""

import json
from collections import Counter, defaultdict
from dataclasses import dataclass

from apps.ml.artifacts import content_hash, read_csv
from apps.ml.ingestion import LoadedTable
from apps.ml.settings import PipelineError, Settings
from apps.ml.text import clean_text, comparison_key

SKILL_SOURCES = (
    ("resumes", "skills", "resume_frequency"),
    ("jobs", "must_have_skills", "required_frequency"),
    ("jobs", "nice_to_have_skills", "optional_frequency"),
)
VOCABULARY_COLUMNS = (
    "skill_id",
    "canonical_name",
    "normalized_name",
    "original_variants",
    "frequency",
    "resume_frequency",
    "required_frequency",
    "optional_frequency",
    "mapping_status",
)


@dataclass(frozen=True)
class Vocabulary:
    rows: list[dict]
    canonical_ids: dict[str, str]
    aliases: dict[str, str]
    raw_distinct_counts: dict[str, int]

    def normalize_list(self, values: list[str] | None, settings: Settings):
        if values is None:
            return None, None
        normalized = dict.fromkeys(comparison_key(value, settings.text) for value in values)
        canonical = list(dict.fromkeys(self.aliases.get(value, value) for value in normalized))
        return canonical, [self.canonical_ids[value] for value in canonical]


def reviewed_aliases(settings: Settings, observed: set[str]) -> dict[str, str]:
    if settings.aliases is None:
        return {}
    aliases = {}
    for index, row in enumerate(read_csv(settings.aliases, {"alias", "canonical_name"}), start=2):
        alias = comparison_key(row["alias"] or "", settings.text)
        target = comparison_key(row["canonical_name"] or "", settings.text)
        if (
            not alias
            or alias == target
            or alias in aliases
            or alias not in observed
            or target not in observed
        ):
            raise PipelineError(f"Invalid reviewed alias at CSV row {index}.")
        aliases[alias] = target
    if aliases.keys() & aliases.values():
        raise PipelineError("Reviewed aliases must point directly to canonical skills.")
    return aliases


def build_vocabulary(tables: dict[str, LoadedTable], settings: Settings) -> Vocabulary:
    observed = defaultdict(Counter)
    counters = defaultdict(Counter)
    raw_distinct = {}
    for role, column, source in SKILL_SOURCES:
        raw = set()
        for row in tables[role].rows:
            for original in row[column] or ():
                key = comparison_key(original, settings.text)
                raw.add(original)
                observed[key][original] += 1
                counters[key][source] += 1
        raw_distinct[column] = len(raw)
    aliases = reviewed_aliases(settings, set(observed))
    grouped = defaultdict(Counter)
    origins = defaultdict(Counter)
    for key, spellings in observed.items():
        canonical = aliases.get(key, key)
        grouped[canonical].update(spellings)
        origins[canonical].update(counters[key])
    reviewed = set(aliases.values())
    rows = []
    canonical_ids = {}
    for key in sorted(grouped):
        variants = grouped[key]
        canonical = min(observed[key], key=lambda spelling: (-observed[key][spelling], spelling))
        counts = {source: origins[key][source] for _, _, source in SKILL_SOURCES}
        skill_id = "skill_" + content_hash(key)
        canonical_ids[key] = skill_id
        rows.append(
            {
                "skill_id": skill_id,
                "canonical_name": clean_text(canonical, settings.text),
                "normalized_name": key,
                "original_variants": json.dumps(sorted(variants), ensure_ascii=False),
                "frequency": sum(counts.values()),
                **counts,
                "mapping_status": "reviewed_alias" if key in reviewed else "exact",
            }
        )
    return Vocabulary(rows, canonical_ids, aliases, raw_distinct)
