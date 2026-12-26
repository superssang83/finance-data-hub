"""Load captured Blackbaud accounts into the canonical account table."""

import json
from datetime import datetime
from pathlib import Path

from db import connect

ROOT = Path(__file__).resolve().parents[2]
ACCOUNTS_DIR = ROOT / "raw" / "blackbaud" / "accounts"
SOURCE_SYSTEM = "blackbaud"


def parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value)


def read_account_rows() -> list[tuple]:
    rows = []
    for path in sorted(ACCOUNTS_DIR.glob("offset-*.json")):
        page = json.loads(path.read_text())
        for item in page["value"]:
            rows.append(
                (
                    item["account_id"],
                    SOURCE_SYSTEM,
                    item["account_id"],
                    item["account_number"],
                    item.get("description"),
                    item.get("class"),
                    item.get("cashflow"),
                    item.get("working_capital"),
                    item["prevent_data_entry"],
                    parse_datetime(item.get("date_added")),
                    item.get("added_by"),
                    parse_datetime(item.get("date_modified")),
                    item.get("modified_by"),
                )
            )
    return rows


def load_accounts(rows: list[tuple]) -> None:
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM account")
            existing = cur.fetchone()[0]
            if existing:
                raise RuntimeError(
                    f"account already has {existing} rows; load into an empty table"
                )
            cur.executemany(
                """
                INSERT INTO account (
                    account_id, source_system, source_account_id, account_number,
                    description, account_class, cashflow, working_capital,
                    prevent_data_entry, source_date_added, source_added_by,
                    source_date_modified, source_modified_by
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
                """,
                rows,
            )
        conn.commit()


def main() -> None:
    rows = read_account_rows()
    load_accounts(rows)
    print("accounts", len(rows))


if __name__ == "__main__":
    main()