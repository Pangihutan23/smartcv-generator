"""Exact vocabulary matching and evidence-backed, unresolved skill mentions."""

import csv
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from rapidfuzz import fuzz, process

from .schemas import Item, Method, Skill, SkillKind
from .sections import Line, normalized

VOCABULARY = Path(__file__).resolve().parents[3] / "datasets/metadata/skill_vocabulary.csv"
SKILL_SECTIONS = {"skills", "technical", "soft"}
KNOWN: dict[str, SkillKind] = {
    "c++": "programming_language",
    "c#": "programming_language",
    "java": "programming_language",
    "python": "programming_language",
    "javascript": "programming_language",
    "typescript": "programming_language",
    "go": "programming_language",
    "r": "programming_language",
    "c": "programming_language",
    "sql": "programming_language",
    ".net": "framework",
    "fastapi": "framework",
    "django": "framework",
    "node.js": "platform",
    "react": "library",
    "scikit-learn": "library",
    "numpy": "library",
    "pandas": "library",
    "postgresql": "database",
    "mysql": "database",
    "mongodb": "database",
    "git": "tool",
    "docker": "tool",
    "excel": "tool",
    "linux": "platform",
    "ci/cd": "methodology",
    "agile": "methodology",
    "scrum": "methodology",
    "communication": "soft",
    "teamwork": "soft",
    "leadership": "soft",
    "komunikasi": "soft",
    "kerja sama": "soft",
    "kepemimpinan": "soft",
    "problem solving": "soft",
}
CONTEXT = re.compile(
    r"(?i)\b(?:using|with|used|built in|hands-on|proficient in|menggunakan|memakai|"
    r"menguasai|berpengalaman (?:dengan|dalam)|developed in|dibangun dengan)\b"
)
UNSUPPORTED = re.compile(
    r"(?i)\b(?:no experience|not (?:used|familiar|proficient)|never (?:used|worked)|"
    r"without experience|tanpa pengalaman|tidak (?:menggunakan|menguasai)|"
    r"belum (?:pernah|menguasai)|"
    r"interested in learning|ingin belajar|required skills|wajib menguasai)\b"
)
DELIMITER = re.compile(r"\s*[,;•|]\s*")
ATOMIC = re.compile(r"[\w.+#/-]+(?: [\w.+#/-]+){0,3}$")
STACK = re.compile(r"(?i)^(?:tech(?:nologies)?(?: stack)?|stack|teknologi|tools|alat)\s*:\s*")


def boundary(key: str) -> str:
    return (
        r"(?<![\w+#/.-])"
        + r"\s+".join(re.escape(part) for part in key.split())
        + (r"(?![\w+#/-]|\.[\w])")
    )


@dataclass(frozen=True)
class Vocabulary:
    aliases: dict[str, tuple[str, str]]
    pattern: re.Pattern
    names: tuple[str, ...]


@lru_cache(maxsize=1)
def load_vocabulary() -> Vocabulary:
    aliases, names = {}, set()
    try:
        with VOCABULARY.open(encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                identity = row["canonical_name"], row["skill_id"]
                names.add(identity[0])
                for name in [
                    row["normalized_name"],
                    row["canonical_name"],
                    *json.loads(row["original_variants"]),
                ]:
                    if key := normalized(name):
                        aliases[key] = identity
    except (OSError, ValueError, KeyError):
        aliases, names = {}, set()
    options = sorted(aliases.keys() | KNOWN.keys(), key=lambda key: (-len(key), key))
    return Vocabulary(
        aliases, re.compile("|".join(map(boundary, options)), re.I), tuple(sorted(names))
    )


def skill_metadata(
    value: str, vocabulary: Vocabulary, *, contextual: bool, kind: SkillKind | None = None
) -> Skill:
    key = normalized(value)
    match = vocabulary.aliases.get(key)
    classification = KNOWN.get(key, kind or "unknown")
    recognition = "recognized" if match else "contextual" if contextual else "unresolved"
    alternatives = []
    if match is None and len(key) >= 5:
        alternatives = [
            name
            for name, _, _ in process.extract(
                key,
                vocabulary.names,
                processor=normalized,
                scorer=fuzz.ratio,
                score_cutoff=87,
                limit=3,
            )
            if normalized(name) != key
        ]
    return Skill(
        original_name=value,
        normalized_name=normalized(match[0]) if match else key,
        canonical_id=match[1] if match else None,
        type=classification,
        recognition=recognition,
        possible_aliases=alternatives,
    )


def make_skill(
    value: str,
    line: Line,
    vocabulary: Vocabulary,
    method: Method,
    *,
    contextual: bool,
    kind: SkillKind | None = None,
    quote: str | None = None,
) -> Item:
    meta = skill_metadata(value, vocabulary, contextual=contextual, kind=kind)
    repository_category = "soft" if meta.type == "soft" or line.section == "soft" else None
    if repository_category is None and (
        meta.type not in {"unknown", "other"} or line.section == "technical"
    ):
        repository_category = "technical"
    values = {"name": vocabulary.aliases.get(normalized(value), (value, ""))[0]}
    if repository_category:
        values["category"] = repository_category
    notes = [] if repository_category else ["Choose a repository skill category."]
    if meta.recognition == "unresolved":
        notes.append("Review this skill, which is outside the canonical vocabulary.")
    return Item(
        category="skills",
        group="skills",
        values=values,
        evidence=[line.evidence(method, quote)],
        method=method,
        status="needs_clarification" if notes else "pending_review",
        notes=notes,
        skill=meta,
    )


def list_values(text: str, vocabulary: Vocabulary) -> list[str]:
    parts = []
    known = vocabulary.aliases.keys() | KNOWN.keys()
    for item in DELIMITER.split(text):
        value = item.strip().rstrip(".").strip()
        if not value:
            continue
        key = normalized(value)
        conjunction = re.split(r"\s+(?:and|dan)\s+", value, flags=re.I)
        if (
            key not in known
            and len(conjunction) > 1
            and all(normalized(name) in known for name in conjunction)
        ):
            parts.extend(conjunction)
        else:
            parts.append(value)
    return parts


def candidates(line: Line, vocabulary: Vocabulary):
    text = line.text
    if line.section in {"personal", "languages"} or UNSUPPORTED.search(text):
        return
    explicit = line.section in SKILL_SECTIONS
    stack = STACK.match(text)
    if explicit or stack:
        value = text[stack.end() :] if stack else text
        for name in list_values(value, vocabulary):
            if 1 <= len(name) <= 75 and ATOMIC.fullmatch(name):
                key = normalized(name)
                yield name, "dictionary" if key in vocabulary.aliases else "rule_based", bool(stack)
        if stack:
            return
    contextual = CONTEXT.search(text)
    if (
        not explicit
        and not contextual
        and line.section
        not in {
            "summary",
            "work-experiences",
            "internships",
            "projects",
            "header",
            "unclassified",
        }
    ):
        return
    for match in vocabulary.pattern.finditer(text):
        value = match.group()
        key = normalized(value)
        if (
            not explicit
            and len(key) <= 2
            and key != "c#"
            and (not contextual or match.start() < contextual.end())
        ):
            continue
        if not explicit and not contextual and key not in vocabulary.aliases:
            continue
        yield value, "dictionary" if key in vocabulary.aliases else "rule_based", not explicit
    if contextual and not explicit:
        mention = re.match(
            r"\s+((?:[A-Za-z]+[a-z][A-Z]\w*|[A-Za-z]\w*[.-][A-Za-z]\w*))(?=[\s,.;)]|$)",
            text[contextual.end() :],
        )
        if mention:
            name = mention[1]
            if normalized(name) not in vocabulary.aliases and normalized(name) not in KNOWN:
                yield name, "rule_based", True


def extract_skills(lines: list[Line], vocabulary: Vocabulary) -> list[Item]:
    groups = defaultdict(list)
    for line in lines:
        local = set()
        for value, method, contextual in candidates(line, vocabulary):
            if normalized(value) in local:
                continue
            local.add(normalized(value))
            item = make_skill(value, line, vocabulary, method, contextual=contextual)
            key = item.skill.canonical_id or item.skill.normalized_name
            groups[key].append(item)
    items = []
    for matches in groups.values():
        first = matches[0]
        for other in matches[1:]:
            if len(first.evidence) < 12 and other.evidence[0] not in first.evidence:
                first.evidence.extend(other.evidence)
            if (
                other.values.get("category")
                and first.values.get("category") != other.values["category"]
            ):
                if first.values.get("category"):
                    note = "The skill appears under different categories. Confirm its category."
                    if note not in first.notes:
                        first.notes.append(note)
                    first.status = "needs_clarification"
                else:
                    first.values["category"] = other.values["category"]
                    first.notes = [note for note in first.notes if not note.startswith("Choose")]
                    if not first.notes:
                        first.status = "pending_review"
        items.append(first)
    return items
