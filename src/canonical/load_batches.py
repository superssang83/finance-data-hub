"""Load captured Blackbaud journal-entry batches into the canonical table."""

import json
from datetime import datetime
from pathlib import Path

from db import connect

ROOT = Path(__file__).resolve().parents[2]
BATCH_LIST = ROOT / "raw" / "blackbaud" / "journalentrybatches" / "offset-0000.json"
SOURCE_SYSTEM = "blackbaud"


def parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value)


def read_batch_rows() -> list[tuple]:
    page = json.loads(BATCH_LIST.read_text())
    rows = []
    for item in page["value"]:
        rows.append(
            (
                item["batch_id"],
                SOURCE_SYSTEM,
                item["batch_id"],
                item["ui_batch_id"],
                item.get("description"),
                item["batch_status"],
                parse_datetime(item.get("date_added")),
                item.get("added_by"),
                parse_datetime(item.get("date_modified")),
                item.get("modified_by"),
            )
        )
    return rows


def load_batches(rows: list[tuple]) -> None:
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM journal_batch")
            existing = cur.fetchone()[0]
            if existing:
                raise RuntimeError(
                    f"journal_batch already has {existing} rows; load into an empty table"
                )
            cur.executemany(
                """
                INSERT INTO journal_batch (
                    journal_batch_id, source_system, source_batch_id, ui_batch_id,
                    description, batch_status, source_date_added, source_added_by,
                    source_date_modified, source_modified_by
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
                """,
                rows,
            )
        conn.commit()


def main() -> None:
    rows = read_batch_rows()
    load_batches(rows)
    print("batches", len(rows))


if __name__ == "__main__":
    main()