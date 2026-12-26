"""Load captured Blackbaud journal lines into the canonical table."""

import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from db import connect

ROOT = Path(__file__).resolve().parents[2]
BATCH_ROOT = ROOT / "raw" / "blackbaud" / "journalentrybatches"
SOURCE_SYSTEM = "blackbaud"


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    return datetime.fromisoformat(value).date()


def blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def load_account_ids(cur) -> dict[str, int]:
    cur.execute("SELECT account_number, account_id FROM account")
    return {account_number: account_id for account_number, account_id in cur.fetchall()}


def read_line_rows(account_ids: dict[str, int]) -> list[tuple]:
    rows = []
    batch_list = json.loads((BATCH_ROOT / "offset-0000.json").read_text())
    for batch in batch_list["value"]:
        batch_id = batch["batch_id"]
        folder = BATCH_ROOT / str(batch_id)
        for path in sorted(folder.glob("journalentries-offset-*.json")):
            page = json.loads(path.read_text(), parse_float=Decimal)
            for line in page["value"]:
                reverse_id = line.get("reverse_transaction_id") or None
                rows.append(
                    (
                        line["journal_entry_id"],
                        SOURCE_SYSTEM,
                        line["journal_entry_id"],
                        batch_id,
                        account_ids[line["account_number"]],
                        line["line_number"],
                        line.get("journal"),
                        line["type_code"],
                        line.get("encumbrance"),
                        line["amount"],
                        parse_date(line.get("post_date")),
                        blank_to_none(line.get("reference")),
                        blank_to_none(line.get("notes")),
                        reverse_id,
                        parse_date(line.get("reverse_date")),
                    )
                )
    return rows


def load_journal_lines(rows: list[tuple]) -> None:
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM journal_line")
            existing = cur.fetchone()[0]
            if existing:
                raise RuntimeError(
                    f"journal_line already has {existing} rows; load into an empty table"
                )
            cur.executemany(
                """
                INSERT INTO journal_line (
                    journal_line_id, source_system, source_journal_entry_id,
                    journal_batch_id, account_id, line_number, source_journal,
                    type_code, encumbrance, amount, post_date, reference, notes,
                    reverse_transaction_id, reverse_date
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
                """,
                rows,
            )
        conn.commit()


def main() -> None:
    with connect() as conn:
        with conn.cursor() as cur:
            account_ids = load_account_ids(cur)
    rows = read_line_rows(account_ids)
    load_journal_lines(rows)
    print("journal_lines", len(rows))


if __name__ == "__main__":
    main()