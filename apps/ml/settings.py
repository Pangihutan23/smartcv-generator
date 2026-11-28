"""Read and validate the local dataset pipeline configuration."""

from dataclasses import dataclass
from math import isclose
from pathlib import Path
from re import Pattern
from re import compile as compile_pattern
from re import error as PatternError

import yaml

PIPELINE_VERSION = "1.0.0"
SCHEMA_VERSION = "1"
ROLES = ("resumes", "jobs", "matches")
PARTITIONS = ("train", "validation", "test")


class PipelineError(Exception):
    """An expected pipeline failure with a concise diagnostic."""


def within(root: Path, path: Path) -> Path:
    resolved = path.resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise PipelineError(f"Path is outside {root.name}: {path.name}")
    return resolved


def section(config: dict, name: str, keys: set[str]) -> dict:
    value = config.get(name)
    if not isinstance(value, dict) or value.keys() != keys:
        raise PipelineError(f"Invalid configuration section: {name}")
    return value


@dataclass(frozen=True)
class TextSettings:
    unicode_nfc: bool = True
    remove_controls: bool = True
    preserve_line_breaks: bool = True


@dataclass(frozen=True)
class Settings:
    root: Path
    output_root: Path
    config: dict
    source_files: dict[str, Path]
    inventory: Path
    source_metadata: Path
    outputs: dict[str, Path]
    proportions: dict[str, float]
    seed: int
    text: TextSettings
    resume_id_pattern: Pattern
    job_id_pattern: Pattern
    max_years_experience: int
    report_content_duplicates: bool
    aliases: Path | None

    def output(self, group: str, filename: str | None = None) -> Path:
        path = self.outputs[group]
        candidate = path if filename is None else path / filename
        target = within(path if filename is not None else self.output_root, candidate)
        if target in (
            self.inventory,
            self.source_metadata,
            self.aliases,
            *self.source_files.values(),
        ):
            raise PipelineError("An output path collides with a protected input.")
        return target


def load_settings(root: Path, config_path: Path, *, output_root: Path | None = None) -> Settings:
    root = root.resolve()
    output_root = root if output_root is None else output_root.resolve()
    config_path = within(root, config_path if config_path.is_absolute() else root / config_path)
    try:
        config = yaml.safe_load(config_path.read_text(encoding="utf-8-sig"))
        if not isinstance(config, dict):
            raise PipelineError("Pipeline configuration must be a YAML mapping.")
        return parse_settings(root, output_root, config)
    except (OSError, UnicodeError, ValueError, TypeError, yaml.YAMLError) as error:
        raise PipelineError(
            f"Invalid configuration: {config_path.name} ({type(error).__name__})"
        ) from error


def parse_settings(root: Path, output_root: Path, config: dict) -> Settings:
    source = section(config, "source", {"files", "inventory", "metadata"})
    files = section(source, "files", set(ROLES))
    output = section(config, "output", {"interim", "processed", "splits", "metadata", "report"})
    raw = root / "datasets" / "raw"
    metadata = root / "datasets" / "metadata"
    # Restrict output locations even when a local configuration is edited.
    outputs = {
        name: within(output_root / "datasets" / name, output_root / path)
        for name, path in output.items()
        if name != "report"
    }
    outputs["report"] = within(output_root / "docs", output_root / output["report"])
    if outputs["report"].suffix.lower() != ".md":
        raise PipelineError("The quality report path must be a Markdown file.")
    if outputs["report"] == root / "docs/DATASET_DOCUMENTATION.md":
        raise PipelineError("The quality report cannot replace the source audit.")
    split = section(config, "split", {"seed", *PARTITIONS})
    proportions = {key: split[key] for key in PARTITIONS}
    if type(split["seed"]) is not int:
        raise PipelineError("Split seed must be an integer.")
    if any(type(value) not in (float, int) or not 0 < value < 1 for value in proportions.values()):
        raise PipelineError("Split proportions must be greater than zero and below one.")
    if not isclose(sum(proportions.values()), 1):
        raise PipelineError("Split proportions must sum to one.")
    text = section(config, "text", {"unicode_nfc", "remove_controls", "preserve_line_breaks"})
    validation = section(
        config, "validation", {"resume_id_pattern", "job_id_pattern", "max_years_experience"}
    )
    duplicates = section(config, "duplicates", {"report_content_without_ids"})
    skills = section(config, "skills", {"reviewed_aliases"})
    if any(type(value) is not bool for value in (*text.values(), *duplicates.values())):
        raise PipelineError("Text and duplicate options must be booleans.")
    if (
        type(validation["max_years_experience"]) is not int
        or validation["max_years_experience"] < 0
    ):
        raise PipelineError("max_years_experience must be a nonnegative integer.")
    try:
        resume_pattern = compile_pattern(validation["resume_id_pattern"])
        job_pattern = compile_pattern(validation["job_id_pattern"])
    except PatternError as error:
        raise PipelineError("Invalid source identifier pattern.") from error
    alias_path = skills["reviewed_aliases"]
    return Settings(
        root,
        output_root,
        config,
        {name: within(raw, root / path) for name, path in files.items()},
        within(metadata, root / source["inventory"]),
        within(metadata, root / source["metadata"]),
        outputs,
        proportions,
        split["seed"],
        TextSettings(**text),
        resume_pattern,
        job_pattern,
        validation["max_years_experience"],
        duplicates["report_content_without_ids"],
        within(metadata, root / alias_path) if alias_path is not None else None,
    )
