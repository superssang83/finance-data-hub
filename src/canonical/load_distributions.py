"""Load captured Blackbaud distributions into the canonical table."""

import json
from decimal import Decimal
from pathlib import Path

from db import connect

ROOT = Path(__file__).resolve().parents[2]
BATCH_ROOT = ROOT / "raw" / "blackbaud" / "journalentrybatches"
SOURCE_SYSTEM = "blackbaud"


def blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def read_distribution_rows() -> list[tuple]:
    rows = []
    batch_list = json.loads((BATCH_ROOT / "offset-0000.json").read_text())
    for batch in batch_list["value"]:
        batch_id = batch["batch_id"]
        folder = BATCH_ROOT / str(batch_id)
        for path in sorted(folder.glob("journalentries-offset-*.json")):
            page = json.loads(path.read_text(), parse_float=Decimal)
            for line in page["value"]:
                journal_line_id = line["journal_entry_id"]
                for distribution in line.get("distributions") or []:
                    rows.append(
                        (
                            distribution["distribution_id"],
                            SOURCE_SYSTEM,
                            distribution["distribution_id"],
                            journal_line_id,
                            blank_to_none(distribution.get("ui_project_id")),
                            distribution.get("account_class"),
                            distribution["amount"],
                            distribution.get("percent"),
                        )
                    )
    return rows


def load_distributions(rows: list[tuple]) -> None:
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM journal_distribution")
            existing = cur.fetchone()[0]
            if existing:
                raise RuntimeError(
                    "journal_distribution already has "
                    f"{existing} rows; load into an empty table"
                )
            cur.executemany(
                """
                INSERT INTO journal_distribution (
                    journal_distribution_id, source_system, source_distribution_id,
                    journal_line_id, ui_project_id, account_class, amount, percent
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s
                )
                """,
                rows,
            )
        conn.commit()


def main() -> None:
    rows = read_distribution_rows()
    load_distributions(rows)
    print("distributions", len(rows))


if __name__ == "__main__":
    main()