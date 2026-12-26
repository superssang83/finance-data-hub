"""Create isolated import runs and reuse pages only inside an unfinished run."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from urllib.error import HTTPError
from urllib.parse import urlparse

COMPLETE_NAME = "COMPLETE"
RUN_PREFIX = "run-"
DEFAULT_API_BASE = "https://api.sky.blackbaud.com/generalledger/v1"
LOCAL_API_HOSTS = {"127.0.0.1", "localhost"}


class QuotaExceeded(RuntimeError):
    """The provider has exhausted the available call volume."""


def is_quota_error(error: HTTPError, detail: str) -> bool:
    return error.code == 403 and "quota" in detail.casefold()


def api_base() -> str:
    """Return the SKY API base URL, allowing a localhost override for tests."""
    override = os.environ.get("BLACKBAUD_API_BASE")
    if not override:
        return DEFAULT_API_BASE
    parsed = urlparse(override)
    if parsed.hostname not in LOCAL_API_HOSTS:
        raise RuntimeError("BLACKBAUD_API_BASE override is limited to localhost")
    return override.rstrip("/")


def utc_run_name(now: datetime | None = None) -> str:
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%S%fZ")
    return f"{RUN_PREFIX}{stamp}"


def list_run_dirs(base: Path) -> list[Path]:
    if not base.exists():
        return []
    runs = [path for path in base.iterdir() if path.is_dir() and path.name.startswith(RUN_PREFIX)]
    return sorted(runs, key=lambda path: path.name)


def start_run(base: Path) -> Path:
    base.mkdir(parents=True, exist_ok=True)
    run_dir = base / utc_run_name()
    if run_dir.exists():
        raise RuntimeError(f"Import run already exists: {run_dir}")
    run_dir.mkdir()
    return run_dir


def resume_run(base: Path) -> Path:
    runs = list_run_dirs(base)
    if not runs:
        raise RuntimeError("No import run to resume")
    latest = runs[-1]
    if (latest / COMPLETE_NAME).is_file():
        raise RuntimeError("Latest import is already complete")
    return latest


def mark_complete(run_dir: Path) -> None:
    complete = run_dir / COMPLETE_NAME
    if complete.exists():
        raise RuntimeError(f"Import run is already complete: {run_dir}")
    complete.write_text(datetime.now(timezone.utc).isoformat() + "\n", encoding="utf-8")


def load_or_fetch_page(path: Path, fetch: Callable[[], bytes], *, resume: bool) -> dict:
    if resume and path.is_file():
        raw = path.read_bytes()
    else:
        raw = fetch()

    page = json.loads(raw)
    rows = page.get("value")
    if not isinstance(rows, list):
        raise ValueError(f"Invalid page content: {path}")
    if "count" not in page:
        raise ValueError(f"Missing count in page: {path}")

    if not (resume and path.is_file()):
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_bytes(raw)
        temporary.replace(path)
    return page


def page_count(page: dict, path: Path) -> int:
    try:
        count = int(page["count"])
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid count in page: {path}") from exc
    if count < 0:
        raise ValueError(f"Invalid count in page: {path}")
    return count


def advance_pagination(*, saved: int, rows: list, count: int, path: Path) -> bool:
    """Return True when more pages are required.

    Pagination ends when the number of saved rows equals the response count.
    An empty page before that point is an error.
    """
    if not rows and saved < count:
        raise RuntimeError(f"Empty page before count was reached: {path}")
    if saved > count:
        raise RuntimeError(f"Saved more rows than count: {path}")
    return saved < count
