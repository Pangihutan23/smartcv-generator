"""SmartCV AI backend package."""

import sys
from pathlib import Path

# The documented Uvicorn entry point runs from apps/api.
_project_root = str(Path(__file__).resolve().parents[3])
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)
