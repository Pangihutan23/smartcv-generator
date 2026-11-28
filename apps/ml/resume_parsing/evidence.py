"""Validate references against the extracted document, including exact offsets."""

from collections.abc import Iterable

from .schemas import Document, Evidence, Item
from .sections import normalize_display, normalized


def valid_evidence(document: Document, evidence: Evidence) -> bool:
    index = evidence.block - 1
    if not 0 <= index < len(document.blocks):
        return False
    block = document.blocks[index]
    return (
        evidence.block == block.id
        and evidence.page == block.page
        and evidence.paragraph == block.paragraph
        and evidence.bounds == block.bounds
        and 0 <= evidence.start < evidence.end <= len(block.text)
        and block.text[evidence.start : evidence.end] == evidence.quote
    )


def merge_results(document: Document, items: Iterable[Item]) -> tuple[list[Item], int]:
    results = []
    index: dict[tuple, Item] = {}
    groups: dict[tuple, list[Item]] = {}
    rejected = 0
    for item in items:
        if not item.evidence or not all(valid_evidence(document, ref) for ref in item.evidence):
            rejected += 1
            continue
        for key, value in item.values.items():
            if isinstance(value, str):
                item.values[key] = normalize_display(value)
            elif isinstance(value, list) and all(isinstance(entry, str) for entry in value):
                item.values[key] = [normalize_display(entry) for entry in value]
        fields = tuple(
            sorted((name, normalized(str(value))) for name, value in item.values.items())
        )
        skill = item.skill
        identity = (
            ("skill", skill.canonical_id or skill.normalized_name)
            if skill
            else (item.category, item.group, item.evidence[0].block, item.evidence[0].start)
        )
        key = (*identity, fields)
        if key in index:
            saved = index[key]
            for evidence in item.evidence:
                if evidence not in saved.evidence and len(saved.evidence) < 16:
                    saved.evidence.append(evidence)
            continue
        peers = groups.setdefault(identity, [])
        for peer in peers:
            disagree = any(
                peer.values.get(name) != item.values[name]
                for name in peer.values.keys() & item.values.keys()
            )
            if disagree:
                for entry in (peer, item):
                    note = (
                        "Extraction methods or source values disagree. Confirm the correct choice."
                    )
                    entry.status = "needs_clarification"
                    if note not in entry.notes:
                        entry.notes.append(note)
        peers.append(item)
        index[key] = item
        results.append(item)
    return results, rejected
