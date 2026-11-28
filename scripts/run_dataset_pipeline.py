"""Run the SmartCV AI dataset pipeline from the project virtual environment."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from apps.ml.runner import COMMANDS, run  # noqa: E402
from apps.ml.settings import PipelineError, load_settings  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=COMMANDS)
    parser.add_argument("--config", type=Path, default=Path("configs/dataset_pipeline.yaml"))
    args = parser.parse_args()
    try:
        print(f"Dataset pipeline: {args.command}")
        run(args.command, load_settings(ROOT, args.config))
    except (PipelineError, OSError) as error:
        print(f"Dataset pipeline failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
