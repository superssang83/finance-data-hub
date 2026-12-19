# AI Finance

A personal learning project for financial data integration using the Blackbaud Financial Edge NXT Developer Sandbox and synthetic test data. The goal is to build a Python API client, design a source-independent PostgreSQL model, and implement reproducible accounting calculations.

## Roadmap

1. Confirm personal sandbox access and register a personal SKY application.
2. Verify the registered OAuth redirect URI and sandbox destination, then make a read-only request from Python.
3. Inspect actual account, journal batch, journal entry, and distribution responses. Prioritize posted journal lines, debit and credit amounts, posting dates, and allocations.
4. Design the canonical model and document field mappings, identifiers, and reconciliation rules.
5. Implement raw capture, validation, canonical storage, and deterministic accounting services in small, testable steps.

Company-account access previously worked in the SKY API Console. Personal-account access and Python OAuth are separate checks.

## Local setup

Create a Python virtual environment with `python3 -m venv .venv` when ready. Use `.env.example` as the template for a local `.env` once personal sandbox credentials are available. Match the redirect URI to the registration in the Developer Portal before starting OAuth.
