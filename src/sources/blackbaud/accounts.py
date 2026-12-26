"""Read general-ledger accounts from the SKY sandbox."""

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


def accounts_url() -> str:
    return f"{api_base()}/accounts"


def get_accounts(
    access_token: str,
    subscription_key: str,
    *,
    limit: int = 500,
    offset: int = 0,
) -> bytes:
    query = urlencode({"limit": limit, "offset": offset})
    request = Request(
        f"{accounts_url()}?{query}",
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
        raise


def save_accounts(
    access_token: str,
    subscription_key: str,
    folder: Path,
    *,
    resume: bool = False,
) -> int:
    folder.mkdir(parents=True, exist_ok=True)
    offset = 0
    saved = 0
    expected_count: int | None = None
    while True:
        path = folder / f"offset-{offset:04d}.json"
        page = load_or_fetch_page(
            path,
            lambda current_offset=offset: get_accounts(
                access_token, subscription_key, limit=500, offset=current_offset
            ),
            resume=resume,
        )
        rows = page["value"]
        count = page_count(page, path)
        if expected_count is None:
            expected_count = count
        elif count != expected_count:
            raise RuntimeError(f"Account count changed during import: {path}")
        saved += len(rows)
        if not advance_pagination(saved=saved, rows=rows, count=expected_count, path=path):
            return saved
        offset += len(rows)
