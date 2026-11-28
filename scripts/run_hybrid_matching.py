"""Run the local SmartCV hybrid matching experiment."""

import argparse
import json
import sys
from pathlib import Path

from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from apps.ml.hybrid_matching.config import OUTPUT, load_config  # noqa: E402
from apps.ml.hybrid_matching.semantic import build_research_embeddings  # noqa: E402
from apps.ml.matching.config import load_config as load_baseline_config  # noqa: E402
from apps.ml.matching.data import load_dataset  # noqa: E402
from apps.ml.settings import PipelineError  # noqa: E402


def embed(data, config, skip: bool, selected: str | None) -> None:
    jobs = [data.jobs[job] for job in sorted(data.jobs)]
    completed = 0
    for model in (selected,) if selected else config.models:
        if skip and (OUTPUT / "embeddings" / model / "manifest.json").is_file():
            completed += 1
            continue
        print(f"Encoding research records with {model} on CPU.", flush=True)
        try:
            result = build_research_embeddings(model, config, data.resumes, jobs, data.provenance)
        except (PipelineError, RuntimeError, ValueError, OSError, ImportError) as error:
            print(f"Could not encode {model}: {error}", file=sys.stderr, flush=True)
            continue
        print(
            json.dumps(
                {
                    "model": model,
                    "batch_size": result["batch_size"],
                    "dimension": result["dimension"],
                    "unique": result["unique_texts"],
                    "generation": result["encoding"],
                }
            ),
            flush=True,
        )
        completed += 1
    if not completed:
        raise PipelineError(
            "No sentence encoder is available. Download a pinned local model first."
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("embed", "validation", "test", "report", "compare"))
    parser.add_argument("--reuse-embeddings", action="store_true")
    parser.add_argument("--model", choices=("minilm", "e5"), help="Select a model for embed.")
    args = parser.parse_args()
    try:
        config = load_config()
        baseline_config = load_baseline_config()
        data = load_dataset(baseline_config)
        with threadpool_limits(limits=config.torch_threads, user_api="blas"):
            if args.command in {"embed", "compare"}:
                embed(data, config, args.reuse_embeddings, args.model)
            if args.command != "embed":
                from apps.ml.hybrid_matching.experiment import run_experiment

                run_experiment(args.command, data, baseline_config, config)
    except (PipelineError, KeyError, ValueError, OSError, RuntimeError) as error:
        print(f"Hybrid matching failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
