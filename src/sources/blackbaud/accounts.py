"""Read one page of general-ledger accounts from the SKY sandbox."""

import ssl
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import certifi

ACCOUNTS_URL = "https://api.sky.blackbaud.com/generalledger/v1/accounts"


def get_accounts(
    access_token: str,
    subscription_key: str,
    *,
    limit: int = 500,
    offset: int = 0,
) -> bytes:
    query = urlencode({"limit": limit, "offset": offset})
    request = Request(
        f"{ACCOUNTS_URL}?{query}",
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

def save_accounts(access_token: str, subscription_key: str) -> int:
    folder = Path("raw/blackbaud/accounts")
    folder.mkdir(parents=True, exist_ok=True)
    offset = 0
    saved = 0
    while True:
        raw = get_accounts(access_token, subscription_key, limit=500, offset=offset)
        page = json.loads(raw.decode("utf-8"))
        rows = page.get("value") or []
        (folder / f"offset-{offset:04d}.json").write_bytes(raw)
        saved += len(rows)
        if len(rows) < 500:
            return saved
        offset += len(rows)