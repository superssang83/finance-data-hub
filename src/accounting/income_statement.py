"""Return overall and department income-statement totals."""

import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "canonical"))

from db import connect

YEARLY_SQL = """
SELECT
    EXTRACT(YEAR FROM l.post_date)::int AS year,
    SUM(
        CASE
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '4'
                 AND l.type_code = 'Credit' THEN l.amount
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '4'
                 AND l.type_code = 'Debit' THEN -l.amount
            ELSE 0
        END
    ) AS revenue,
    SUM(
        CASE
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '5'
                 AND l.type_code = 'Debit' THEN l.amount
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '5'
                 AND l.type_code = 'Credit' THEN -l.amount
            ELSE 0
        END
    ) AS expense
FROM journal_line AS l
JOIN account AS a ON a.account_id = l.account_id
WHERE (%s::int IS NULL OR EXTRACT(YEAR FROM l.post_date)::int = %s)
GROUP BY 1
ORDER BY 1
"""

MONTHLY_SQL = """
SELECT
    EXTRACT(YEAR FROM l.post_date)::int AS year,
    EXTRACT(MONTH FROM l.post_date)::int AS month,
    SUM(
        CASE
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '4'
                 AND l.type_code = 'Credit' THEN l.amount
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '4'
                 AND l.type_code = 'Debit' THEN -l.amount
            ELSE 0
        END
    ) AS revenue,
    SUM(
        CASE
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '5'
                 AND l.type_code = 'Debit' THEN l.amount
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '5'
                 AND l.type_code = 'Credit' THEN -l.amount
            ELSE 0
        END
    ) AS expense
FROM journal_line AS l
JOIN account AS a ON a.account_id = l.account_id
WHERE (%s::int IS NULL OR EXTRACT(YEAR FROM l.post_date)::int = %s)
GROUP BY 1, 2
ORDER BY 1, 2
"""

DEPARTMENT_YEARLY_SQL = """
SELECT
    EXTRACT(YEAR FROM l.post_date)::int AS year,
    SPLIT_PART(a.account_number, '-', 3) AS department,
    SUM(
        CASE
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '4'
                 AND l.type_code = 'Credit' THEN l.amount
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '4'
                 AND l.type_code = 'Debit' THEN -l.amount
            ELSE 0
        END
    ) AS revenue,
    SUM(
        CASE
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '5'
                 AND l.type_code = 'Debit' THEN l.amount
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '5'
                 AND l.type_code = 'Credit' THEN -l.amount
            ELSE 0
        END
    ) AS expense
FROM journal_line AS l
JOIN account AS a ON a.account_id = l.account_id
WHERE (%s::int IS NULL OR EXTRACT(YEAR FROM l.post_date)::int = %s)
GROUP BY 1, 2
ORDER BY 1, 2
"""

DEPARTMENT_MONTHLY_SQL = """
SELECT
    EXTRACT(YEAR FROM l.post_date)::int AS year,
    EXTRACT(MONTH FROM l.post_date)::int AS month,
    SPLIT_PART(a.account_number, '-', 3) AS department,
    SUM(
        CASE
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '4'
                 AND l.type_code = 'Credit' THEN l.amount
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '4'
                 AND l.type_code = 'Debit' THEN -l.amount
            ELSE 0
        END
    ) AS revenue,
    SUM(
        CASE
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '5'
                 AND l.type_code = 'Debit' THEN l.amount
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '5'
                 AND l.type_code = 'Credit' THEN -l.amount
            ELSE 0
        END
    ) AS expense
FROM journal_line AS l
JOIN account AS a ON a.account_id = l.account_id
WHERE (%s::int IS NULL OR EXTRACT(YEAR FROM l.post_date)::int = %s)
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3
"""

DEPARTMENT_LIST_SQL = """
SELECT
    SPLIT_PART(a.account_number, '-', 3) AS department,
    COUNT(*) AS account_count,
    COUNT(*) FILTER (
        WHERE EXISTS (
            SELECT 1
            FROM journal_line AS l
            WHERE l.account_id = a.account_id
              AND LEFT(SPLIT_PART(a.account_number, '-', 2), 1) IN ('4', '5')
        )
    ) AS accounts_with_posted_pnl
FROM account AS a
GROUP BY 1
ORDER BY 1
"""

DETAIL_SQL = """
SELECT
    CASE
        WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '4' THEN 'revenue'
        ELSE 'expense'
    END AS line_type,
    SPLIT_PART(a.account_number, '-', 2) AS account_code,
    MIN(a.description) AS description,
    SUM(
        CASE
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '4'
                 AND l.type_code = 'Credit' THEN l.amount
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '4'
                 AND l.type_code = 'Debit' THEN -l.amount
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '5'
                 AND l.type_code = 'Debit' THEN l.amount
            WHEN LEFT(SPLIT_PART(a.account_number, '-', 2), 1) = '5'
                 AND l.type_code = 'Credit' THEN -l.amount
            ELSE 0
        END
    ) AS amount
FROM journal_line AS l
JOIN account AS a ON a.account_id = l.account_id
WHERE LEFT(SPLIT_PART(a.account_number, '-', 2), 1) IN ('4', '5')
  AND (%s::int IS NULL OR EXTRACT(YEAR FROM l.post_date)::int = %s)
  AND (%s::text IS NULL OR SPLIT_PART(a.account_number, '-', 3) = %s)
GROUP BY 1, 2
ORDER BY 1, 2
"""


def _money(value) -> Decimal:
    return value or Decimal("0")


def overall_income_statement_yearly(year: int | None = None) -> list[dict]:
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(YEARLY_SQL, (year, year))
            rows = []
            for report_year, revenue, expense in cur.fetchall():
                revenue = _money(revenue)
                expense = _money(expense)
                rows.append(
                    {
                        "year": report_year,
                        "revenue": revenue,
                        "expense": expense,
                        "net_income": revenue - expense,
                    }
                )
            return rows


def overall_income_statement_monthly(year: int | None = None) -> list[dict]:
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(MONTHLY_SQL, (year, year))
            rows = []
            for report_year, report_month, revenue, expense in cur.fetchall():
                revenue = _money(revenue)
                expense = _money(expense)
                rows.append(
                    {
                        "year": report_year,
                        "month": report_month,
                        "revenue": revenue,
                        "expense": expense,
                        "net_income": revenue - expense,
                    }
                )
            return rows


def department_income_statement_yearly(year: int | None = None) -> list[dict]:
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(DEPARTMENT_YEARLY_SQL, (year, year))
            rows = []
            for report_year, department, revenue, expense in cur.fetchall():
                revenue = _money(revenue)
                expense = _money(expense)
                rows.append(
                    {
                        "year": report_year,
                        "department": department,
                        "revenue": revenue,
                        "expense": expense,
                        "net_income": revenue - expense,
                    }
                )
            return rows


def department_income_statement_monthly(year: int | None = None) -> list[dict]:
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(DEPARTMENT_MONTHLY_SQL, (year, year))
            rows = []
            for report_year, report_month, department, revenue, expense in cur.fetchall():
                revenue = _money(revenue)
                expense = _money(expense)
                rows.append(
                    {
                        "year": report_year,
                        "month": report_month,
                        "department": department,
                        "revenue": revenue,
                        "expense": expense,
                        "net_income": revenue - expense,
                    }
                )
            return rows


def list_departments() -> list[dict]:
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(DEPARTMENT_LIST_SQL)
            return [
                {
                    "department": department,
                    "account_count": account_count,
                    "accounts_with_posted_pnl": accounts_with_posted_pnl,
                }
                for department, account_count, accounts_with_posted_pnl in cur.fetchall()
            ]


def income_statement_detail(
    year: int | None = None,
    department: str | None = None,
) -> list[dict]:
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(DETAIL_SQL, (year, year, department, department))
            return [
                {
                    "line_type": line_type,
                    "account_code": account_code,
                    "description": description,
                    "amount": _money(amount),
                }
                for line_type, account_code, description, amount in cur.fetchall()
            ]


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "monthly":
        year = int(sys.argv[2]) if len(sys.argv) > 2 else None
        for row in overall_income_statement_monthly(year):
            print(
                row["year"],
                row["month"],
                row["revenue"],
                row["expense"],
                row["net_income"],
            )
        return

    if len(sys.argv) > 1 and sys.argv[1] == "department":
        year = int(sys.argv[2]) if len(sys.argv) > 2 else None
        for row in department_income_statement_yearly(year):
            print(
                row["year"],
                row["department"],
                row["revenue"],
                row["expense"],
                row["net_income"],
            )
        return

    if len(sys.argv) > 1 and sys.argv[1] == "department-monthly":
        year = int(sys.argv[2]) if len(sys.argv) > 2 else None
        for row in department_income_statement_monthly(year):
            print(
                row["year"],
                row["month"],
                row["department"],
                row["revenue"],
                row["expense"],
                row["net_income"],
            )
        return

    if len(sys.argv) > 1 and sys.argv[1] == "departments":
        for row in list_departments():
            print(
                row["department"],
                row["account_count"],
                row["accounts_with_posted_pnl"],
            )
        return

    if len(sys.argv) > 1 and sys.argv[1] == "detail":
        year = int(sys.argv[2]) if len(sys.argv) > 2 else None
        department = sys.argv[3] if len(sys.argv) > 3 else None
        for row in income_statement_detail(year, department):
            print(
                row["line_type"],
                row["account_code"],
                row["description"],
                row["amount"],
            )
        return

    year = int(sys.argv[1]) if len(sys.argv) > 1 else None
    for row in overall_income_statement_yearly(year):
        print(
            row["year"],
            row["revenue"],
            row["expense"],
            row["net_income"],
        )


if __name__ == "__main__":
    main()