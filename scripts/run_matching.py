"""Run the SmartCV AI retrieval benchmark from the project root."""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

import pyarrow as pa

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from apps.ml.matching.config import CONFIG_PATH, CUTOFFS, METHODS, load_config  # noqa: E402
from apps.ml.matching.data import load_dataset  # noqa: E402
from apps.ml.matching.experiment import test_frozen, validate  # noqa: E402
from apps.ml.matching.registry import open_frozen  # noqa: E402
from apps.ml.matching.service import Ranker, rank_resumes_for_job  # noqa: E402
from apps.ml.settings import PipelineError  # noqa: E402


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    actions = parser.add_subparsers(dest="command", required=True)
    actions.add_parser("inspect", help="Verify schemas, provenance, relationships and groups.")
    evaluation = actions.add_parser(
        "evaluate", help="Compare variants or evaluate the frozen test."
    )
    evaluation.add_argument("--split", required=True, choices=("validation", "test"))
    rank = actions.add_parser("rank", help="Score the research candidate pool for one job.")
    rank.add_argument("--job-id", required=True)
    rank.add_argument("--method", choices=METHODS, default="rrf")
    rank.add_argument("--top-k", type=int, choices=CUTOFFS, default=10)
    actions.add_parser("compare", help="Run validation, freeze, test and report.")
    actions.add_parser("report", help="Generate plots and Markdown from saved evaluations.")
    return parser.parse_args()


def run(args) -> None:
    config = load_config(args.config)
    data = load_dataset(config)
    output = config.output_dir(ROOT)
    if args.command == "inspect":
        print(
            json.dumps(
                data.audit
                | {
                    "provenance": data.provenance,
                    "training_corpus": data.training_lineage(),
                },
                indent=2,
            )
        )
        return
    if args.command == "rank":
        if args.job_id not in data.jobs:
            raise PipelineError("The requested job identifier does not exist.")
        models, _ = open_frozen(output, data, config)
        matches = rank_resumes_for_job(
            Ranker(data.resumes, models),
            data.jobs[args.job_id],
            args.method,
            args.top_k,
        )
        print(json.dumps([asdict(match) for match in matches], ensure_ascii=False, indent=2))
        return
    if args.command == "compare" or (args.command == "evaluate" and args.split == "validation"):
        validate(data, config, output)
    if args.command == "compare" or (args.command == "evaluate" and args.split == "test"):
        test_frozen(data, config, output)
    if args.command in {"compare", "report"}:
        from apps.ml.matching.reporting import publish_report

        _, frozen = open_frozen(output, data, config)
        report, figures = publish_report(
            data,
            frozen,
            output,
            ROOT / "docs/BASELINE_EXPERIMENT_RESULTS.md",
        )
        print(f"Saved {len(figures)} figures and {report.name}.")


def main() -> int:
    try:
        run(parse_args())
    except (PipelineError, ValueError, KeyError, OSError, pa.ArrowException) as error:
        print(f"Matching failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
