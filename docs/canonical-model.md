# Canonical model draft

This document maps the Financial Edge NXT sandbox responses captured under `raw/blackbaud/` to a source-independent PostgreSQL model. The mapping is accepted. The executable schema is `sql/001_canonical_schema.sql`.

Observed source totals:

- 8,387 accounts
- 455 posted journal-entry batches
- 96,290 posted journal lines
- 105,142 distributions

## Design goals

- Keep source lineage so every canonical row can be traced to a Blackbaud identifier.
- Store posted journal lines and their distributions as separate grains.
- Use `NUMERIC` for money. Parse source amounts with `Decimal`, never `float`.
- Do not add a journal-line amount and its distribution amounts in the same total.
- Keep the first schema limited to accounts, batches, journal lines, and distributions.

## Grain

| Source response | Canonical table | Grain |
| --- | --- | --- |
| `GET /accounts` | `account` | One general-ledger account |
| `GET /journalentrybatches` | `journal_batch` | One posted batch header |
| `GET /journalentrybatches/{batch_id}/journalentries` | `journal_line` | One debit or credit line |
| Nested `distributions` on each journal line | `journal_distribution` | One allocation of a journal line |

A batch is a folder of lines. A journal line is one side of a posting. A distribution splits that line across project, class, and transaction-code dimensions.

The line field `journal` is the source journal or module, such as `Payroll` or `Accounts Payable`. It is not the batch description and not the journal-entry identifier.

## Proposed tables

```sql
CREATE TABLE account (
    account_id              BIGINT PRIMARY KEY,
    source_system           TEXT NOT NULL,
    source_account_id       BIGINT NOT NULL,
    account_number          TEXT NOT NULL,
    description             TEXT,
    account_class           TEXT,
    cashflow                TEXT,
    working_capital         TEXT,
    prevent_data_entry      BOOLEAN NOT NULL,
    source_date_added       TIMESTAMP,
    source_added_by         TEXT,
    source_date_modified    TIMESTAMP,
    source_modified_by      TEXT,
    UNIQUE (source_system, source_account_id),
    UNIQUE (source_system, account_number)
);

CREATE TABLE journal_batch (
    journal_batch_id        BIGINT PRIMARY KEY,
    source_system           TEXT NOT NULL,
    source_batch_id         BIGINT NOT NULL,
    ui_batch_id             TEXT NOT NULL,
    description             TEXT,
    batch_status            TEXT NOT NULL,
    source_date_added       TIMESTAMP,
    source_added_by         TEXT,
    source_date_modified    TIMESTAMP,
    source_modified_by      TEXT,
    UNIQUE (source_system, source_batch_id),
    UNIQUE (source_system, ui_batch_id)
);

CREATE TABLE journal_line (
    journal_line_id         BIGINT PRIMARY KEY,
    source_system           TEXT NOT NULL,
    source_journal_entry_id BIGINT NOT NULL,
    journal_batch_id        BIGINT NOT NULL REFERENCES journal_batch (journal_batch_id),
    account_id              BIGINT NOT NULL REFERENCES account (account_id),
    line_number             INTEGER NOT NULL,
    source_journal          TEXT,
    type_code               TEXT NOT NULL CHECK (type_code IN ('Debit', 'Credit')),
    encumbrance             TEXT,
    amount                  NUMERIC(19, 4) NOT NULL CHECK (amount >= 0),
    post_date               DATE NOT NULL,
    reference               TEXT,
    notes                   TEXT,
    reverse_transaction_id  BIGINT,
    reverse_date            DATE,
    UNIQUE (source_system, source_journal_entry_id),
    UNIQUE (journal_batch_id, line_number)
);

CREATE TABLE journal_distribution (
    journal_distribution_id BIGINT PRIMARY KEY,
    source_system           TEXT NOT NULL,
    source_distribution_id  BIGINT NOT NULL,
    journal_line_id         BIGINT NOT NULL REFERENCES journal_line (journal_line_id),
    ui_project_id           TEXT,
    account_class           TEXT,
    amount                  NUMERIC(19, 4) NOT NULL CHECK (amount >= 0),
    percent                 NUMERIC(9, 6),
    UNIQUE (source_system, source_distribution_id)
);
```

`account_id`, `journal_batch_id`, `journal_line_id`, and `journal_distribution_id` can reuse the source identifiers for this first sandbox load. The `source_*` columns remain so a later source can use different keys.

## Field mapping

### Account

| Source field | Canonical column | Notes |
| --- | --- | --- |
| `account_id` | `source_account_id` | Unique in the captured chart |
| `account_number` | `account_number` | Journal lines join on this value |
| `description` | `description` | |
| `class` | `account_class` | One account has `class = null` |
| `cashflow` | `cashflow` | |
| `working_capital` | `working_capital` | |
| `prevent_data_entry` | `prevent_data_entry` | |
| `date_added` | `source_date_added` | Audit timestamp, not a posting date |
| `added_by` | `source_added_by` | |
| `date_modified` | `source_date_modified` | |
| `modified_by` | `source_modified_by` | |

### Journal batch

| Source field | Canonical column | Notes |
| --- | --- | --- |
| `batch_id` | `source_batch_id` | Required to fetch lines |
| `ui_batch_id` | `ui_batch_id` | User-visible batch number |
| `description` | `description` | |
| `batch_status` | `batch_status` | Current capture is `Posted` only |
| `date_added` | `source_date_added` | Batch creation time |
| `added_by` | `source_added_by` | |
| `date_modified` | `source_date_modified` | |
| `modified_by` | `source_modified_by` | |

Posted batch `1` (`BB - 1`) has `count = 0`. Keep the batch header even when it has no lines.

### Journal line

| Source field | Canonical column | Notes |
| --- | --- | --- |
| `journal_entry_id` | `source_journal_entry_id` | Unique across captured lines |
| parent `batch_id` | `journal_batch_id` | Comes from the request path, not the line payload |
| `account_number` | `account_id` | Look up `account.account_number` |
| `line_number` | `line_number` | Unique within a batch |
| `journal` | `source_journal` | Source module or journal name |
| `type_code` | `type_code` | `Debit` or `Credit` |
| `encumbrance` | `encumbrance` | `Regular` or `Encumbrance` |
| `amount` | `amount` | Always non-negative in the capture |
| `post_date` | `post_date` | Accounting date for reports |
| `reference` | `reference` | |
| `notes` | `notes` | |
| `reverse_transaction_id` | `reverse_transaction_id` | `0` means no reversal |
| `reverse_date` | `reverse_date` | Present on 135 reversing lines |

Journal-line payloads do not include `date_added`, `added_by`, `date_modified`, or `modified_by`. Those audit fields stay on the batch.

### Distribution

| Source field | Canonical column | Notes |
| --- | --- | --- |
| `distribution_id` | `source_distribution_id` | Unique in the capture |
| parent `journal_entry_id` | `journal_line_id` | |
| `ui_project_id` | `ui_project_id` | Blank on 41,305 distributions |
| `account_class` | `account_class` | Class on the allocation, which can differ from the account header |
| `amount` | `amount` | Use this for project reporting |
| `percent` | `percent` | Keep for lineage; 459 captured rows have `percent = 0` while `amount` is populated |

## Reconciliation rules

1. Trial balance and period totals use `journal_line.amount`, signed by `type_code`.
2. Project or grant reporting uses `journal_distribution.amount`.
3. For every journal line, `journal_line.amount` must equal the sum of its `journal_distribution.amount` values.
4. For every posted batch, debit line amounts must equal credit line amounts.
5. In the current capture, debit total equals credit total: `913416349.38`.
6. Every captured line `account_number` exists in the account list.
7. Do not use `percent` to recompute money. Use stored distribution amounts.

Example of the double-count rule:

- Line amount `10000.00`
- Distributions `9200.00`, `100.00`, `700.00`

The line contributes `10000.00` to the trial balance. The three distributions contribute `10000.00` to project reporting. Adding both grains would report `20000.00`.

## Deferred fields

Leave these out of the first tables:

- Account `custom_fields` and `default_transaction_codes`
- Line `custom_fields` and `relative_source_url`
- Distribution `transaction_code_values`

They can become child tables later if grant or custom-field reporting needs them. The raw JSON remains the source of record until then.

## SQL and ORM

Create and inspect the first schema with SQL. `CREATE TABLE`, `NUMERIC`, foreign keys, and `CHECK` constraints make the accounting rules visible. An ORM can be added later for Python loaders if it helps, but reconciliation queries should stay readable as SQL.
