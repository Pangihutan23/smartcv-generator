"""Atomic artifact writes and content-addressed verification."""

import csv
import hashlib
import json
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile

import pyarrow as pa
import pyarrow.parquet as pq

from apps.ml.settings import PipelineError, within


def digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def content_hash(value: object) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
        default=encode_extra_value,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def encode_extra_value(value: object) -> dict:
    if isinstance(value, (date, datetime, time)):
        payload = value.isoformat()
    elif isinstance(value, bytes):
        payload = value.hex()
    elif isinstance(value, (Decimal, timedelta)):
        payload = str(value)
    else:
        raise PipelineError(
            f"Unsupported value in a compatible-schema extension: {type(value).__name__}"
        )
    return {type(value).__name__: payload}


@contextmanager
def atomic_path(path: Path) -> Iterator[Path]:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        dir=path.parent, prefix=".pipeline-", suffix=".tmp", delete=False
    ) as file:
        temp = Path(file.name)
    try:
        yield temp
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def write_text(path: Path, text: str) -> None:
    with atomic_path(path) as temp:
        temp.write_text(text.rstrip("\n") + "\n", encoding="utf-8", newline="\n")


def write_json(path: Path, data: object) -> None:
    write_text(
        path, json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
    )


def read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Expected an object.")
        return data
    except (OSError, UnicodeError, ValueError) as error:
        raise PipelineError(
            f"Missing or invalid {path.name}. Run the preceding pipeline stage."
        ) from error


def read_csv(path: Path, required: set[str]) -> list[dict]:
    try:
        with path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file, strict=True)
            if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
                raise PipelineError(f"Missing or repeated CSV headers: {path.name}")
            if not required.issubset(reader.fieldnames):
                raise PipelineError(f"Required CSV columns are missing: {path.name}")
            return list(reader)
    except (OSError, UnicodeError, csv.Error) as error:
        raise PipelineError(f"Cannot read CSV {path.name}: {type(error).__name__}") from error


def write_csv(path: Path, fields: Sequence[str], rows: list[dict]) -> None:
    with atomic_path(path) as temp, temp.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_parquet(path: Path, table: pa.Table) -> None:
    with atomic_path(path) as temp:
        pq.write_table(table, temp, compression="snappy", version="2.6", row_group_size=10_000)


def describe_artifact(root: Path, path: Path, rows: int | None = None) -> dict:
    path = within(root, path)
    return {
        "path": path.relative_to(root).as_posix(),
        "sha256": digest(path),
        "size_bytes": path.stat().st_size,
        **({"rows": rows} if rows is not None else {}),
    }


def verify_artifact(root: Path, entry: dict) -> Path:
    try:
        path = within(root, root / entry["path"])
        if digest(path) != entry["sha256"] or path.stat().st_size != entry["size_bytes"]:
            raise PipelineError(
                f"Artifact integrity mismatch: {path.name}. Rerun its producing stage."
            )
        if path.suffix == ".parquet" and pq.ParquetFile(path).metadata.num_rows != entry["rows"]:
            raise PipelineError(f"Unexpected row count in {path.name}.")
        return path
    except (OSError, KeyError, TypeError, pa.ArrowException) as error:
        raise PipelineError(
            "Missing or unreadable artifact. Run the preceding pipeline stage."
        ) from error
