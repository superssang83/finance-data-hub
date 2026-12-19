"""Read journal entry batches and their journal lines from the SKY sandbox."""

import json
import ssl
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import certifi

API_BASE = "https://api.sky.blackbaud.com/generalledger/v1"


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
    with urlopen(request, timeout=30, context=context) as response:
        return response.read()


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
    url = f"{API_BASE}/journalentrybatches?{urlencode(query)}"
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
    url = f"{API_BASE}/journalentrybatches/{batch_id}/journalentries?{query}"
    return _get(url, access_token, subscription_key)


def save_journal_entries(
    access_token: str,
    subscription_key: str,
    *,
    status: str | None = None,
) -> int:
    folder = Path("raw/blackbaud/journalentrybatches")
    folder.mkdir(parents=True, exist_ok=True)
    batch_offset = 0
    saved_lines = 0
    while True:
        raw_batches = get_journal_entry_batches(
            access_token,
            subscription_key,
            limit=500,
            offset=batch_offset,
            status=status,
        )
        (folder / f"offset-{batch_offset:04d}.json").write_bytes(raw_batches)
        batches = json.loads(raw_batches.decode("utf-8")).get("value") or []
        for batch in batches:
            batch_id = batch["batch_id"]
            line_offset = 0
            batch_folder = folder / str(batch_id)
            batch_folder.mkdir(parents=True, exist_ok=True)
            while True:
                raw_lines = get_journal_entries(
                    access_token,
                    subscription_key,
                    batch_id,
                    limit=500,
                    offset=line_offset,
                )
                (batch_folder / f"journalentries-offset-{line_offset:04d}.json").write_bytes(raw_lines)
                lines = json.loads(raw_lines.decode("utf-8")).get("value") or []
                saved_lines += len(lines)
                if len(lines) < 500:
                    break
                line_offset += len(lines)
        if len(batches) < 500:
            return saved_lines
        batch_offset += len(batches)