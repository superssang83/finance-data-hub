# Ingestion improvements

This list is the agreed sequence for hardening Blackbaud raw capture in `src/sources/blackbaud/`. Implement one item at a time. Keep the sandbox-only checks. Do not delete or overwrite existing `raw/` data.

## 1. Isolated import runs

Save each import to a new folder: `raw/blackbaud/run-<UTC timestamp>/`.

Create a `COMPLETE` file only after accounts, batches, and journal lines all succeed.

`--resume` continues the latest run only if that run has no `COMPLETE` file. If the latest run is already complete, or if there is no run to continue, raise an error.

A new import without `--resume` always starts a new run folder. Resume must never mix pages from an older completed run into a newer interrupted run.

## 2. Count-based pagination

Decide when pagination ends by using the response `count`, not by stopping when a page has fewer than 500 rows.

If an empty page arrives before `count` is reached, raise an error.

Apply this rule to accounts, journal-entry batches, and journal lines.

A batch whose `count` is `0` is valid and should finish without error.

## 3. Retries and a shared GET client

Follow `Retry-After` for HTTP 429 and quota 403 responses.

Renew the access token on HTTP 401.

Retry timeouts and network errors a limited number of times.

Move the duplicated GET code into `client.py`.

## 4. Refresh token storage

Keep the `refresh_token` in secure storage.

## 5. OAuth callback reliability

In `auth.py`:

- Fix the hang on idle connections by setting a handler timeout.
- Ignore callbacks with the wrong `state` and keep waiting.
- Start the local server before opening the browser.

## 6. Incremental import

Always fetch a fresh batch list.

Request journal lines only for new batches, or for batches whose `date_modified` changed.

## 7. Daily automation

Run the import automatically every day.
