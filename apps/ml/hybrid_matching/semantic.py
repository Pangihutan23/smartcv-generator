"""Local sentence encoder, field-wise embeddings, and research-only storage."""

from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Protocol

import numpy as np

from apps.ml.artifacts import (
    atomic_path,
    describe_artifact,
    digest,
    read_json,
    verify_artifact,
    write_json,
)
from apps.ml.matching.evaluation import resources
from apps.ml.matching.representation import Record
from apps.ml.settings import PipelineError

from .config import JOB_FIELDS, OUTPUT, PAIRS, REPRESENTATION, RESUME_FIELDS, HybridConfig


class Encoder(Protocol):
    dimension: int

    def encode(self, texts: list[str], kind: str, batch_size: int) -> np.ndarray: ...


class LocalEncoder:
    def __init__(self, config: HybridConfig, name: str, output: Path = OUTPUT):
        self.spec = config.models[name]
        self.dimension = self.spec.dimension
        folder = self.spec.directory(name, output)
        weights_path = folder / "model.safetensors"
        if not weights_path.is_file() or digest(weights_path) != self.spec.weights_sha256:
            raise PipelineError(f"Missing or corrupt local weights for {name}.")
        with resources() as load:
            import torch
            from sentence_transformers import SentenceTransformer

            torch.set_num_threads(config.torch_threads)
            self.model = SentenceTransformer(
                str(folder),
                device="cpu",
                local_files_only=True,
                trust_remote_code=False,
                model_kwargs={"use_safetensors": True},
            )
            self.model.max_seq_length = config.max_tokens
            if self.model.get_embedding_dimension() != self.dimension:
                raise PipelineError(f"Unexpected embedding dimension for {name}.")
        self.load_profile = load

    def encode(self, texts: list[str], kind: str, batch_size: int) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        prefix = ("query: " if kind == "job" else "passage: ") if self.spec.prefix else ""
        result = self.model.encode(
            [prefix + text for text in texts],
            batch_size=batch_size,
            show_progress_bar=False,
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        vectors = np.asarray(result, dtype=np.float32)
        if vectors.shape != (len(texts), self.dimension) or not np.isfinite(vectors).all():
            raise PipelineError("Sentence encoder returned invalid vectors.")
        return vectors


@dataclass(frozen=True)
class FieldEmbeddings:
    ids: tuple[str, ...]
    values: dict[str, np.ndarray]


def chunks(text: str, limit: int = 640) -> list[str]:
    """Bound narrative chunks before tokenization while keeping document order."""
    words = text.split()
    result, current, size = [], [], 0
    for word in words:
        if current and size + len(word) + 1 > limit:
            result.append(" ".join(current))
            current, size = [], 0
        if len(word) > limit:
            result.extend(word[start : start + limit] for start in range(0, len(word), limit))
            continue
        current.append(word)
        size += len(word) + 1
    if current:
        result.append(" ".join(current))
    return result


def field_inputs(record: Record, field: str) -> tuple[str, ...]:
    if field == "job_skills":
        values = record.fields["must_have_skills"] + record.fields["nice_to_have_skills"]
    else:
        values = record.fields[field]
    pieces = [piece for text in values for piece in chunks(text)]
    return tuple(dict.fromkeys(pieces))


def encode_records(
    encoder: Encoder,
    records: list[Record],
    kind: str,
    batch_size: int,
) -> tuple[FieldEmbeddings, int]:
    fields = RESUME_FIELDS if kind == "resume" else JOB_FIELDS
    ids = tuple(row.id for row in records)
    if len(set(ids)) != len(ids):
        raise PipelineError("Duplicate IDs in the embedding input.")
    layout = {field: [field_inputs(record, field) for record in records] for field in fields}
    unique = sorted({text for rows in layout.values() for row in rows for text in row})
    vectors = encoder.encode(unique, kind, batch_size)
    indices = {text: i for i, text in enumerate(unique)}
    matrices = {}
    for field, rows in layout.items():
        values = np.zeros((len(records), encoder.dimension), dtype=np.float32)
        for index, parts in enumerate(rows):
            if parts:
                values[index] = vectors[[indices[text] for text in parts]].mean(axis=0)
        norms = np.linalg.norm(values, axis=1, keepdims=True)
        np.divide(values, norms, out=values, where=norms > 0)
        matrices[field] = values
    return FieldEmbeddings(ids, matrices), len(unique)


def available_cosine(query: np.ndarray, candidates: np.ndarray) -> np.ndarray:
    values = np.clip(query @ candidates.T, -1, 1)
    available = np.any(query != 0, axis=1)[:, None] & np.any(candidates != 0, axis=1)[None, :]
    values[~available] = np.nan
    return values


def field_cosines(jobs: FieldEmbeddings, resumes: FieldEmbeddings) -> dict[str, np.ndarray]:
    return {
        name: available_cosine(jobs.values[job_field], resumes.values[resume_field])
        for name, (job_field, resume_field) in PAIRS.items()
    }


def subset(embeddings: FieldEmbeddings, indices: list[int]) -> FieldEmbeddings:
    return FieldEmbeddings(
        tuple(embeddings.ids[i] for i in indices),
        {name: matrix[indices] for name, matrix in embeddings.values.items()},
    )


def benchmark_batches(encoder: Encoder, jobs: list[Record], sizes: tuple[int, ...]) -> list[dict]:
    sample = sorted(
        {text for job in jobs[:96] for name in JOB_FIELDS for text in field_inputs(job, name)}
    )[:96]
    encoder.encode(sample[:4], "job", sizes[0])
    timings = []
    for size in sizes:
        started = perf_counter()
        encoder.encode(sample, "job", size)
        elapsed = perf_counter() - started
        timings.append(
            {
                "batch_size": size,
                "unique_texts": len(sample),
                "seconds": elapsed,
                "texts_per_second": len(sample) / elapsed,
            }
        )
    return timings


def embedding_signature(config: HybridConfig, name: str, provenance: dict) -> dict:
    return {
        "model": config.models[name].model_dump(mode="json"),
        "representation": REPRESENTATION,
        "max_tokens": config.max_tokens,
        "provenance": provenance,
    }


def build_research_embeddings(
    name: str,
    config: HybridConfig,
    resumes: list[Record],
    jobs: list[Record],
    provenance: dict,
    output: Path = OUTPUT,
) -> dict:
    folder = output / "embeddings" / name
    encoder = LocalEncoder(config, name, output)
    batches = benchmark_batches(encoder, jobs, config.batch_sizes)
    batch = max(batches, key=lambda item: item["texts_per_second"])["batch_size"]
    artifacts, counts, times = {}, {}, {}
    for kind, rows in (("resume", resumes), ("job", jobs)):
        with resources() as profile:
            items, unique = encode_records(encoder, rows, kind, batch)
        path = folder / f"{kind}_ids.json"
        write_json(path, {"ids": list(items.ids)})
        files = {"ids": describe_artifact(output, path)}
        for field, array in items.values.items():
            path = folder / f"{kind}_{field}.npy"
            with atomic_path(path) as temp, temp.open("wb") as handle:
                np.save(handle, array, allow_pickle=False)
            files[field] = describe_artifact(output, path)
        artifacts[kind], times[kind], counts[kind] = files, profile, unique
    model_dir = config.models[name].directory(name, output)
    model_files = [
        describe_artifact(output, path)
        for path in sorted(model_dir.rglob("*"))
        if path.is_file() and ".cache" not in path.parts and path.suffix != ".tmp"
    ]
    result = {
        "signature": embedding_signature(config, name, provenance),
        "batch_size": batch,
        "batch_probe": batches,
        "loading": encoder.load_profile,
        "encoding": times,
        "unique_texts": counts,
        "artifacts": artifacts,
        "model_files": model_files,
        "model_bytes": sum(item["size_bytes"] for item in model_files),
        "embedding_bytes": sum(
            item["size_bytes"]
            for files in artifacts.values()
            for field, item in files.items()
            if field != "ids"
        ),
        "dimension": encoder.dimension,
        "device": "cpu",
    }
    write_json(folder / "manifest.json", result)
    return result


def load_research_embeddings(
    name: str,
    config: HybridConfig,
    provenance: dict,
    resume_ids: tuple[str, ...],
    job_ids: tuple[str, ...],
    output: Path = OUTPUT,
) -> tuple[FieldEmbeddings, FieldEmbeddings, dict]:
    manifest = read_json(output / "embeddings" / name / "manifest.json")
    if manifest["signature"] != embedding_signature(config, name, provenance):
        raise PipelineError(f"Embedding provenance changed for {name}.")
    if manifest["dimension"] != config.models[name].dimension:
        raise PipelineError(f"Embedding dimensions changed for {name}.")
    result = []
    for kind, fields, ids in (
        ("resume", RESUME_FIELDS, resume_ids),
        ("job", JOB_FIELDS, job_ids),
    ):
        files = manifest["artifacts"][kind]
        mapped = read_json(verify_artifact(output, files["ids"]))
        if tuple(mapped["ids"]) != ids or len(set(ids)) != len(ids):
            raise PipelineError(f"Embedding ID mapping does not match {kind} records.")
        matrices = {}
        for field in fields:
            arr = np.load(verify_artifact(output, files[field]), mmap_mode="r", allow_pickle=False)
            if (
                arr.shape != (len(ids), manifest["dimension"])
                or arr.dtype != np.float32
                or not np.isfinite(arr).all()
            ):
                raise PipelineError(f"Corrupt {kind} embedding array for {field}.")
            norms = np.linalg.norm(arr, axis=1)
            if not np.all(np.isclose(norms, 1, atol=1e-5) | (norms == 0)):
                raise PipelineError(f"Invalid {kind} embedding norms for {field}.")
            matrices[field] = arr
        result.append(FieldEmbeddings(ids, matrices))
    return result[0], result[1], manifest
