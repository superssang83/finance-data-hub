"""Expose income-statement functions as MCP tools."""

import os
import sys
from decimal import Decimal
from pathlib import Path

from starlette.requests import Request
from starlette.responses import JSONResponse

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "accounting"))

from income_statement import (
    department_income_statement_monthly,
    department_income_statement_yearly,
    income_statement_detail,
    list_departments,
    overall_income_statement_monthly,
    overall_income_statement_yearly,
)
from mcp.server import MCPServer

mcp = MCPServer("finance-data-hub")


@mcp.custom_route("/health", methods=["GET"])
async def health_check(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


def _json_ready(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, list):
        return [_json_ready(item) for item in value]
    if isinstance(value, dict):
        return {key: _json_ready(item) for key, item in value.items()}
    return value


@mcp.tool()
def get_overall_income_statement_yearly(year: int | None = None) -> list[dict]:
    """Return overall revenue, expense, and net income by year."""
    return _json_ready(overall_income_statement_yearly(year))


@mcp.tool()
def get_overall_income_statement_monthly(year: int | None = None) -> list[dict]:
    """Return overall revenue, expense, and net income by month."""
    return _json_ready(overall_income_statement_monthly(year))


@mcp.tool()
def get_department_income_statement_yearly(year: int | None = None) -> list[dict]:
    """Return department revenue, expense, and net income by year."""
    return _json_ready(department_income_statement_yearly(year))


@mcp.tool()
def get_department_income_statement_monthly(year: int | None = None) -> list[dict]:
    """Return department revenue, expense, and net income by month."""
    return _json_ready(department_income_statement_monthly(year))


@mcp.tool()
def get_departments() -> list[dict]:
    """List department codes from the chart of accounts."""
    return _json_ready(list_departments())


@mcp.tool()
def get_income_statement_detail(
    year: int | None = None,
    department: str | None = None,
) -> list[dict]:
    """Return revenue and expense amounts by account code."""
    return _json_ready(income_statement_detail(year, department))


def main() -> None:
    port = int(os.environ.get("PORT", "8000"))
    host = "0.0.0.0" if "PORT" in os.environ else "127.0.0.1"
    mcp.run(
        transport="streamable-http",
        host=host,
        port=port,
        json_response=True,
        stateless_http=True,
    )


if __name__ == "__main__":
    main()