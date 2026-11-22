import logging
from pathlib import Path
from traceback import extract_tb

logger = logging.getLogger("app")


def configure_logging(level: str) -> None:
    logging.basicConfig(format="%(levelname)s %(name)s %(message)s", level=level)
    logger.setLevel(level)
    # Uvicorn's access messages include the raw URL and query string.
    logging.getLogger("uvicorn.access").disabled = True


def log_failure(code: str, exc: Exception, *, level: int = logging.ERROR) -> None:
    """Record the failure type and source location without logging its values."""
    cause = exc.__cause__ or exc
    frames = extract_tb(cause.__traceback__, limit=-1)
    if frames:
        frame = frames[0]
        location = f"{Path(frame.filename).name}:{frame.lineno}"
    else:
        location = "unavailable"
    logger.log(level, "%s error_type=%s location=%s", code, type(cause).__name__, location)
