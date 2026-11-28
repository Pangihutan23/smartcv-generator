"""Isolate native parsers in a child process with a parent-enforced deadline."""

import json
import sys

from .documents import extract_document
from .schemas import Limits, ParseError


def main() -> None:
    kind, config = sys.argv[1:]
    try:
        result = extract_document(kind, sys.stdin.buffer.read(), Limits.model_validate_json(config))
        output = {"document": result.model_dump()}
    except ParseError as error:
        output = {"error": [error.code, error.message, error.status]}
    sys.stdout.buffer.write(json.dumps(output, ensure_ascii=False).encode("utf-8"))


if __name__ == "__main__":
    main()
