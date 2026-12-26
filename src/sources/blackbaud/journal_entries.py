"""Read journal entry batches and their journal lines from the SKY sandbox."""

import ssl
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import certifi

from raw_pages import (
    QuotaExceeded,
    advance_pagination,
    api_base,
    is_quota_error,
    load_or_fetch_page,
    page_count,
)


def _get(url: str, access_token: str, subscription_key: str) -> bytes:
    request = Request(
        url,
        method="GET",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Bb-Api-Subscription-Key": subscription_key,
            "Accept": "application/json",
        },
    )
    context = ssl.create_default_context(cafile=certifi.where())
    try:
        with urlopen(request, timeout=30, context=context) as response:
            return response.read()
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        if is_quota_error(exc, detail):
            raise QuotaExceeded(detail) from exc
        raise RuntimeError(
            f"GET failed with HTTP {exc.code} for {url}: {detail}"
        ) from exc


def get_journal_entry_batches(
    access_token: str,
    subscription_key: str,
    *,
    limit: int = 500,
    offset: int = 0,
    status: str | None = None,
) -> bytes:
    query = {"limit": limit, "offset": offset}
    if status:
        query["status"] = status
    url = f"{api_base()}/journalentrybatches?{urlencode(query)}"
    return _get(url, access_token, subscription_key)


def get_journal_entries(
    access_token: str,
    subscription_key: str,
    batch_id: int,
    *,
    limit: int = 500,
    offset: int = 0,
) -> bytes:
    query = urlencode({"limit": limit, "offset": offset})
    url = f"{api_base()}/journalentrybatches/{batch_id}/journalentries?{query}"
    return _get(url, access_token, subscription_key)


def _save_pages(
    folder: Path,
    filename_prefix: str,
    fetch_page,
    *,
    resume: bool,
) -> tuple[int, list[dict]]:
    folder.mkdir(parents=True, exist_ok=True)
    offset = 0
    saved = 0
    expected_count: int | None = None
    collected: list[dict] = []
    while True:
        path = folder / f"{filename_prefix}{offset:04d}.json"
        page = load_or_fetch_page(
            path,
            lambda current_offset=offset: fetch_page(current_offset),
            resume=resume,
        )
        rows = page["value"]
        count = page_count(page, path)
        if expected_count is None:
            expected_count = count
        elif count != expected_count:
            raise RuntimeError(f"Count changed during import: {path}")
        collected.extend(rows)
        saved += len(rows)
        if not advance_pagination(saved=saved, rows=rows, count=expected_count, path=path):
            return saved, collected
        offset += len(rows)


def save_journal_entries(
    access_token: str,
    subscription_key: str,
    folder: Path,
    *,
    status: str | None = None,
    resume: bool = False,
) -> int:
    folder.mkdir(parents=True, exist_ok=True)
    saved_lines = 0
    batch_offset = 0
    expected_batch_count: int | None = None
    saved_batches = 0
    while True:
        path = folder / f"offset-{batch_offset:04d}.json"
        page = load_or_fetch_page(
            path,
            lambda current_offset=batch_offset: get_journal_entry_batches(
                access_token,
                subscription_key,
                limit=500,
                offset=current_offset,
                status=status,
            ),
            resume=resume,
        )
        batches = page["value"]
        count = page_count(page, path)
        if expected_batch_count is None:
            expected_batch_count = count
        elif count != expected_batch_count:
            raise RuntimeError(f"Batch count changed during import: {path}")
        if status and any(batch.get("batch_status") != status for batch in batches):
            raise ValueError("Batch status does not match the requested import filter")
        saved_batches += len(batches)
        for batch in batches:
            batch_id = batch["batch_id"]
            line_count, _lines = _save_pages(
                folder / str(batch_id),
                "journalentries-offset-",
                lambda current_offset, current_batch_id=batch_id: get_journal_entries(
                    access_token,
                    subscription_key,
                    current_batch_id,
                    limit=500,
                    offset=current_offset,
                ),
                resume=resume,
            )
            saved_lines += line_count
        if not advance_pagination(
            saved=saved_batches, rows=batches, count=expected_batch_count, path=path
        ):
            return saved_lines
        batch_offset += len(batches)
