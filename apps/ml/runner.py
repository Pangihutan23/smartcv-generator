"""Run local preprocessing stages and verify lineage across standalone commands."""

import platform
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from importlib.metadata import version

import pyarrow as pa
import pyarrow.parquet as pq

from apps.ml.artifacts import (
    content_hash,
    describe_artifact,
    digest,
    read_csv,
    read_json,
    verify_artifact,
    write_csv,
    write_json,
    write_parquet,
    write_text,
)
from apps.ml.ingestion import SourceBundle, load_sources, verify_source_files
from apps.ml.preprocessing import Processed, preprocess
from apps.ml.reporting import quality_markdown
from apps.ml.settings import PARTITIONS, PIPELINE_VERSION, SCHEMA_VERSION, PipelineError, Settings
from apps.ml.skills import VOCABULARY_COLUMNS
from apps.ml.splitting import Partitioned, partition
from apps.ml.validation import validation_report

COMMANDS = ("inspect", "validate", "preprocess", "split", "report", "run-all")
AUDIT_COMMANDS = {"inspect", "validate", "preprocess", "run-all"}


@contextmanager
def hold_lock(settings: Settings) -> Iterator[None]:
    directory = settings.output_root / ".cache"
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "dataset-pipeline.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise PipelineError(
                "Another dataset pipeline process is using this output root."
            ) from error
        # The operating system releases the lock when the file is closed.
        yield


def signature(settings: Settings, bundle: SourceBundle) -> dict:
    alias = (
        describe_artifact(settings.root, settings.aliases) if settings.aliases is not None else None
    )
    fingerprint = content_hash(
        {
            "source": bundle.provenance,
            "files": bundle.files,
            "config": settings.config,
            "aliases": alias,
            "pipeline_version": PIPELINE_VERSION,
            "schema_version": SCHEMA_VERSION,
        }
    )
    return {
        "fingerprint": fingerprint,
        "pipeline_version": PIPELINE_VERSION,
        "schema_version": SCHEMA_VERSION,
        "source": bundle.provenance,
        "source_files": bundle.files,
        "reviewed_alias_file": alias,
        "configuration_sha256": content_hash(settings.config),
    }


def verify_inputs(settings: Settings, lineage: dict) -> None:
    if signature(settings, verify_source_files(settings)) != lineage:
        raise PipelineError("Input files or configuration changed during the pipeline.")


def write_table(settings: Settings, group: str, filename: str, table: pa.Table) -> dict:
    path = settings.output(group, filename)
    write_parquet(path, table)
    return {
        **describe_artifact(settings.output_root, path, table.num_rows),
        "schema": [
            {"column": field.name, "type": str(field.type), "nullable": field.nullable}
            for field in table.schema
        ],
    }


def write_records(settings: Settings, group: str, filename: str, data: dict) -> dict:
    path = settings.output(group, filename)
    write_json(path, data)
    return describe_artifact(settings.output_root, path)


def inspect_and_validate(settings: Settings, bundle: SourceBundle):
    tables = load_sources(settings, bundle)
    report = validation_report(tables, bundle, settings)
    write_records(
        settings,
        "metadata",
        "inspection_report.json",
        {
            "source": report["source"],
            "files": report["files"],
            "tables": report["tables"],
            "relationships": report["relationships"],
        },
    )
    write_records(settings, "metadata", "validation_report.json", report)
    for role, entry in report["tables"].items():
        print(
            f"{role}: {entry['rows']} rows, {len(entry['columns'])} columns, "
            f"{entry['unique_ids']} unique IDs, {entry['duplicate_rows']} duplicate rows"
        )
    print(
        f"Validation: {report['errors']} errors, {report['warnings']} warnings. "
        f"{report['relationships']['valid_unique_pairs']} unique positive pairs."
    )
    return tables, report


def prepare(settings: Settings, data: Processed, lineage: dict, report: dict) -> dict:
    verify_inputs(settings, lineage)
    files = {
        "resumes": write_table(settings, "processed", "resumes.parquet", data.resumes),
        "jobs": write_table(settings, "processed", "jobs.parquet", data.jobs),
        "interim_positive_pairs": write_table(
            settings, "interim", "positive_pairs.parquet", data.positives
        ),
        "duplicates": write_records(settings, "metadata", "duplicate_report.json", data.duplicates),
        "inspection": describe_artifact(
            settings.output_root, settings.output("metadata", "inspection_report.json")
        ),
        "validation": describe_artifact(
            settings.output_root, settings.output("metadata", "validation_report.json")
        ),
    }
    skill_path = settings.output("metadata", "skill_vocabulary.csv")
    write_csv(skill_path, VOCABULARY_COLUMNS, data.vocabulary.rows)
    files["skills"] = describe_artifact(settings.output_root, skill_path, len(data.vocabulary.rows))
    manifest = {
        **lineage,
        "artifacts": files,
        "statistics": data.statistics,
        "positive_pairs": report["relationships"]["valid_unique_pairs"],
    }
    write_records(settings, "interim", "preprocess_manifest.json", manifest)
    print(
        f"Preprocessing: {len(data.vocabulary.rows)} canonical skills; "
        f"{data.positives.num_rows} interim pairs."
    )
    return manifest


def checked_stage(
    settings: Settings, group: str, filename: str, lineage: dict
) -> tuple[dict, dict]:
    path = settings.output(group, filename)
    stage = read_json(path)
    if any(stage.get(key) != value for key, value in lineage.items()):
        raise PipelineError(
            f"{filename} was built from different inputs. Rerun the preceding stage."
        )
    try:
        files = {
            key: verify_artifact(settings.output_root, entry)
            for key, entry in stage["artifacts"].items()
        }
    except (TypeError, KeyError, AttributeError) as error:
        raise PipelineError(f"The artifact inventory in {filename} is invalid.") from error
    return stage, files


def split_stage(settings: Settings, data: Partitioned, lineage: dict, prepared: dict) -> dict:
    verify_inputs(settings, lineage)
    if data.positives.num_rows != prepared["positive_pairs"]:
        raise PipelineError("Partition rows differ from the preprocessing count.")
    files = {
        "positive_pairs": write_table(
            settings, "processed", "positive_pairs.parquet", data.positives
        ),
        "job_assignments": write_table(
            settings, "splits", "job_assignments.parquet", data.job_assignments
        ),
        **{
            name + "_split": write_table(settings, "splits", name + ".parquet", data.splits[name])
            for name in PARTITIONS
        },
    }
    manifest = {
        **lineage,
        **data.metrics,
        "source_split": prepared["source_files"]["matches"]["split"],
        "artifacts": files,
        "preprocess_manifest_sha256": digest(
            settings.output("interim", "preprocess_manifest.json")
        ),
    }
    write_records(settings, "splits", "split_manifest.json", manifest)
    for name, entry in data.metrics["counts"].items():
        print(
            f"{name}: {entry['jobs']} jobs, {entry['positive_pairs']} positives, "
            f"{entry['job_groups']} groups"
        )
    return manifest


def report_stage(settings: Settings, lineage: dict) -> dict:
    from apps.ml.visualizations import generate_visualizations

    prepared, paths = checked_stage(settings, "interim", "preprocess_manifest.json", lineage)
    split, _ = checked_stage(settings, "splits", "split_manifest.json", lineage)
    if split["preprocess_manifest_sha256"] != digest(
        settings.output("interim", "preprocess_manifest.json")
    ):
        raise PipelineError("Split manifest refers to a different preprocessing result.")
    report = read_json(paths["validation"])
    duplicates = read_json(paths["duplicates"])
    stats = prepared["statistics"]
    skills = read_csv(paths["skills"], set(VOCABULARY_COLUMNS))
    figures = generate_visualizations(settings, stats, report, split, skills)
    report_path = settings.output("report")
    write_text(report_path, quality_markdown(settings, report, stats, duplicates, split, figures))
    verify_inputs(settings, lineage)
    result = {
        **lineage,
        "random_seed": settings.seed,
        "transformation_configuration": settings.config,
        "environment": {
            "python": platform.python_version(),
            **{name: version(name) for name in ("pyarrow", "pyyaml", "matplotlib", "numpy")},
        },
        "statistics": stats,
        "artifacts": {
            **prepared["artifacts"],
            **split["artifacts"],
            "preprocess_manifest": describe_artifact(
                settings.output_root, settings.output("interim", "preprocess_manifest.json")
            ),
            "split_manifest": describe_artifact(
                settings.output_root, settings.output("splits", "split_manifest.json")
            ),
            "quality_report": describe_artifact(settings.output_root, report_path),
            **{entry["path"].rsplit("/", 1)[-1].removesuffix(".png"): entry for entry in figures},
        },
    }
    write_records(settings, "metadata", "dataset_manifest.json", result)
    print(f"Reporting: {len(figures)} figures and {len(result['artifacts'])} hashed artifacts.")
    return result


def run(command: str, settings: Settings) -> None:
    if command not in COMMANDS:
        raise PipelineError(f"Unknown command: {command}")
    with hold_lock(settings):
        try:
            bundle = verify_source_files(settings)
            lineage = signature(settings, bundle)
            if command in AUDIT_COMMANDS:
                tables, report = inspect_and_validate(settings, bundle)
        except PipelineError as error:
            if command in AUDIT_COMMANDS:
                write_records(
                    settings,
                    "metadata",
                    "validation_report.json",
                    {
                        "status": "invalid",
                        "errors": 1,
                        "warnings": 0,
                        "issues": [
                            {"code": "input_error", "severity": "error", "message": str(error)}
                        ],
                        "excluded_records": [],
                    },
                )
            raise
        if command in AUDIT_COMMANDS and report["errors"]:
            raise PipelineError(
                "Validation failed. See validation_report.json for record-level issues."
            )
        if command in {"inspect", "validate"}:
            verify_inputs(settings, lineage)
            count = sum(len(file["copies"]) for file in bundle.files.values())
            print(f"Source integrity verified for {count} files.")
            return
        if command in {"preprocess", "run-all"}:
            data = preprocess(tables, report, settings)
            prepared = prepare(settings, data, lineage, report)
            if command == "preprocess":
                return
            split_stage(settings, partition(data.jobs, data.positives, settings), lineage, prepared)
        if command == "split":
            prepared, paths = checked_stage(
                settings, "interim", "preprocess_manifest.json", lineage
            )
            jobs = pq.read_table(paths["jobs"])
            positives = pq.read_table(paths["interim_positive_pairs"])
            split_stage(settings, partition(jobs, positives, settings), lineage, prepared)
        if command in {"report", "run-all"}:
            report_stage(settings, lineage)
