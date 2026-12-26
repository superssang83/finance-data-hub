-- Canonical storage for posted accounts, batches, journal lines, and distributions.
-- Apply to an empty local database. Do not load source amounts through floating-point types.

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
