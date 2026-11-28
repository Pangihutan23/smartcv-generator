"""Measure dictionary extraction against the synthetic dataset's weak skill reference."""

import argparse
import json
import sys
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from apps.ml.resume_parsing.evidence import valid_evidence  # noqa: E402
from apps.ml.resume_parsing.schemas import Block, Document  # noqa: E402
from apps.ml.resume_parsing.sections import detect_sections, normalized  # noqa: E402
from apps.ml.resume_parsing.skills import extract_skills, load_vocabulary  # noqa: E402


def evaluate(source: Path) -> dict:
    vocabulary = load_vocabulary()
    if not vocabulary.aliases:
        raise SystemExit("Run Dataset Pipeline first to generate the skill vocabulary.")
    columns = ["summary", "experience_bullets", "skills"]
    totals = dict(
        resumes=0,
        predicted=0,
        reference=0,
        overlap=0,
        resumes_with_predictions=0,
        verified_evidence=0,
    )
    for batch in pq.ParquetFile(source).iter_batches(batch_size=512, columns=columns):
        for row in batch.to_pylist():
            text = "\n".join(filter(None, [row["summary"], *(row["experience_bullets"] or [])]))
            document = Document(format="docx", blocks=[Block(id=1, text=text)])
            items = extract_skills(detect_sections(document)[0], vocabulary)
            predicted = {item.skill.canonical_id for item in items if item.skill.canonical_id}
            reference = {
                vocabulary.aliases[normalized(name)][1]
                for name in row["skills"] or []
                if normalized(name) in vocabulary.aliases
            }
            totals["resumes"] += 1
            totals["predicted"] += len(predicted)
            totals["reference"] += len(reference)
            totals["overlap"] += len(predicted & reference)
            totals["resumes_with_predictions"] += bool(predicted)
            for item in items:
                if item.skill.canonical_id:
                    for ref in item.evidence:
                        if not valid_evidence(document, ref):
                            raise RuntimeError("An extracted skill has invalid evidence.")
                        totals["verified_evidence"] += 1
    return {
        "benchmark": "weak_reference_structured_skill_lists_not_span_annotations",
        "input_columns": columns[:2],
        "canonical_vocabulary_size": len(vocabulary.names),
        **totals,
        "weak_micro_precision": totals["overlap"] / totals["predicted"]
        if totals["predicted"]
        else None,
        "weak_micro_recall": totals["overlap"] / totals["reference"]
        if totals["reference"]
        else None,
    }


def main() -> None:
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument(
        "--input", type=Path, default=ROOT / "datasets/processed/resumes.parquet"
    )
    args = arguments.parse_args()
    print(json.dumps(evaluate(args.input), indent=2))


if __name__ == "__main__":
    main()
