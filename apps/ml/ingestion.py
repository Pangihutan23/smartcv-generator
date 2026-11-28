"""Verify dataset provenance, then load schema-compatible Parquet files."""

from dataclasses import dataclass
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from apps.ml.artifacts import digest, read_csv
from apps.ml.settings import ROLES, PipelineError, Settings, within

STRINGS = pa.list_(pa.string())
SCHEMAS = {
    "resumes": pa.schema(
        [
            ("resume_id", pa.string()),
            ("role", pa.string()),
            ("seniority", pa.string()),
            ("years_experience", pa.int64()),
            ("industry", pa.string()),
            ("education", pa.string()),
            ("skills", STRINGS),
            ("summary", pa.string()),
            ("experience_bullets", STRINGS),
        ]
    ),
    "jobs": pa.schema(
        [
            ("job_id", pa.string()),
            ("job_title", pa.string()),
            ("seniority", pa.string()),
            ("industry", pa.string()),
            ("must_have_skills", STRINGS),
            ("nice_to_have_skills", STRINGS),
            ("description", pa.string()),
            ("responsibilities", STRINGS),
            ("requirements", STRINGS),
        ]
    ),
    "matches": pa.schema([("job_id", pa.string()), ("relevant_resume_ids", STRINGS)]),
}
IDS = {"resumes": "resume_id", "jobs": "job_id", "matches": "job_id"}
INVENTORY_COLUMNS = {
    "dataset_role",
    "split",
    "source_path",
    "incoming_path",
    "organized_path",
    "upstream_path",
    "size_bytes",
    "sha256",
    "rows",
    "columns",
}
SOURCE_COLUMNS = {
    "dataset_id",
    "repository_url",
    "revision",
    "license",
    "asset_role",
    "upstream_path",
    "sha256",
    "size_bytes",
}


@dataclass(frozen=True)
class SourceBundle:
    provenance: dict
    files: dict[str, dict]


@dataclass(frozen=True)
class LoadedTable:
    rows: list[dict]
    schema: pa.Schema
    inspection: dict


def location(root: Path, path: Path) -> str:
    if path.is_relative_to(root):
        return path.relative_to(root).as_posix()
    if path.is_relative_to(root.parent):
        return "../" + path.relative_to(root.parent).as_posix()
    return path.name


def checked_file(root: Path, path: Path, expected_hash: str, expected_size: int) -> dict:
    if not path.is_file():
        raise PipelineError(f"Dataset file not found: {location(root, path)}")
    try:
        measured_hash = digest(path)
        size = path.stat().st_size
    except OSError as error:
        raise PipelineError(f"Could not read dataset file {location(root, path)}.") from error
    if measured_hash != expected_hash or size != expected_size:
        raise PipelineError(f"Source integrity mismatch: {location(root, path)}")
    return {"path": location(root, path), "sha256": measured_hash, "size_bytes": size}


def verify_source_files(settings: Settings) -> SourceBundle:
    inventory = read_csv(settings.inventory, INVENTORY_COLUMNS)
    sources = read_csv(settings.source_metadata, SOURCE_COLUMNS)
    if len(inventory) != len(ROLES) or {row["dataset_role"] for row in inventory} != set(ROLES):
        raise PipelineError("The inventory must identify one file for each core dataset.")
    split_names = {row["split"] for row in inventory}
    if len(split_names) != 1 or not all(split_names):
        raise PipelineError("The core shards must come from the same documented source split.")
    root = settings.root
    files = {}
    provenance = None
    all_paths = set()
    for row in sorted(inventory, key=lambda item: item["dataset_role"]):
        role = row["dataset_role"]
        matches = [
            item
            for item in sources
            if item["asset_role"] == role and item["upstream_path"] == row["upstream_path"]
        ]
        if len(matches) != 1:
            raise PipelineError(f"Source metadata must identify one upstream shard for {role}.")
        upstream = matches[0]
        current = {
            key: upstream[key] for key in ("dataset_id", "repository_url", "revision", "license")
        }
        if provenance is not None and current != provenance:
            raise PipelineError("Inconsistent dataset provenance in source metadata.")
        provenance = current
        try:
            expected_hash = row["sha256"].lower()
            size = int(row["size_bytes"])
            count = int(row["rows"])
            columns = int(row["columns"])
            if upstream["sha256"].lower() != expected_hash or int(upstream["size_bytes"]) != size:
                raise PipelineError(f"Inventory and upstream source disagree on {role}.")
            original = (root / row["source_path"]).resolve()
            incoming = within(root / "datasets/raw/incoming", root / row["incoming_path"])
            organized = within(root / "datasets/raw", root / row["organized_path"])
        except (ValueError, TypeError, AttributeError) as error:
            raise PipelineError(f"Invalid inventory entry for {role}.") from error
        if organized != settings.source_files[role]:
            raise PipelineError(f"Configured source and inventory disagree on {role}.")
        paths = {"original": original, "incoming": incoming, "organized": organized}
        if len(set(paths.values())) != len(paths) or any(
            path in all_paths for path in paths.values()
        ):
            raise PipelineError("Each inventory file location must be distinct.")
        all_paths.update(paths.values())
        files[role] = {
            "split": row["split"],
            "upstream_path": row["upstream_path"],
            "rows": count,
            "columns": columns,
            "copies": {
                name: checked_file(root, path, expected_hash, size) for name, path in paths.items()
            },
        }
    return SourceBundle(provenance or {}, files)


def compatible(expected: pa.DataType, present: pa.DataType) -> bool:
    if pa.types.is_list(expected):
        return (pa.types.is_list(present) or pa.types.is_large_list(present)) and compatible(
            expected.value_type,
            present.value_type,
        )
    if pa.types.is_string(expected):
        return pa.types.is_string(present) or pa.types.is_large_string(present)
    return pa.types.is_integer(expected) and pa.types.is_signed_integer(present)


def load_parquet(path: Path, role: str) -> LoadedTable:
    if not path.is_file():
        raise PipelineError(f"Parquet file not found: {path.name}")
    try:
        source = pq.ParquetFile(path)
        schema = source.schema_arrow.remove_metadata()
        if len(set(schema.names)) != len(schema.names):
            raise PipelineError(f"Duplicate column names in {role}.")
        for field in SCHEMAS[role]:
            if field.name not in schema.names:
                raise PipelineError(f"Required column missing: {role}.{field.name}")
            dtype = schema.field(field.name).type
            if not compatible(field.type, dtype):
                raise PipelineError(f"Incompatible type for {role}.{field.name}: {dtype}")
        table = source.read()
    except (OSError, pa.ArrowException) as error:
        raise PipelineError(f"Cannot read Parquet {path.name}: {type(error).__name__}") from error
    columns = [
        {
            "name": field.name,
            "type": str(field.type),
            "nullable": field.nullable,
            "null_count": table[field.name].null_count,
        }
        for field in schema
    ]
    return LoadedTable(
        table.to_pylist(),
        schema,
        {
            "rows": table.num_rows,
            "columns": columns,
            "row_groups": source.num_row_groups,
            "parquet_version": source.metadata.format_version,
        },
    )


def load_sources(settings: Settings, bundle: SourceBundle) -> dict[str, LoadedTable]:
    tables = {role: load_parquet(settings.source_files[role], role) for role in ROLES}
    for role, table in tables.items():
        if (
            len(table.rows) != bundle.files[role]["rows"]
            or len(table.schema) != bundle.files[role]["columns"]
        ):
            raise PipelineError(f"Parquet count differs from verified inventory for {role}.")
    return tables
