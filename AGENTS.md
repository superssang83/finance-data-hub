# Project instructions

- Keep this personal learning project independent of company projects and dashboards. Use the Financial Edge NXT Developer Sandbox through the personal developer account and synthetic fixtures. Keep company credentials and data out of this workspace.
- Verify the registered redirect URI and authorized sandbox destination before API requests. Use read-only requests. Never fall back to a production environment.
- Keep secrets in local configuration or appropriate secret storage. Never request credentials through chat or print, log, or commit them. Use placeholder-only examples.
- Separate source clients, raw capture, transformations, canonical storage, and accounting logic. Prefer a modular monolith and build only the current scope.
- Prioritize posted journal lines and their distributions. Preserve source lineage and validate reconciliation without counting the parent amount and its allocations twice. Use deterministic Python and SQL, `Decimal` and PostgreSQL `NUMERIC` for money.
- Review actual source responses and documented accounting requirements before finalizing the schema. Explain raw SQL as well as ORM choices.
- Teach in Korean. Write code, identifiers, comments, docs, and commits in English. Explain purpose and trade-offs, relate them to web development and accounting, and leave room for the project owner to write code.
- Work in small steps. Obtain approval before advancing phases and introduce dependencies only when the current task requires them.
