"""Host: builds the FastMCP server and runs it (HTTP for remote use, stdio for local clients)."""
from __future__ import annotations

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

from .clock import Clock
from .config import Settings
from .db import Database
from .tools import register_all
from .tools._common import Runtime

INSTRUCTIONS = (
    "Personal medical records: treatments, doctor visits, payments and documents. "
    "Always fetch facts with the tools; never guess dates or amounts, and never add up payments yourself - use the computed totals. "
    "Before any tool that creates, changes or deletes data, tell the user exactly what will be saved and get their confirmation. "
    "When the user shares a bill, prescription or report, extract the key facts, show them for review, then save via the tools. "
    "Call get_current_date if you need today's date."
)


def build_server(settings: Settings, clock: Clock | None = None) -> FastMCP:
    db = Database(settings)
    rt = Runtime(db, clock or Clock(settings.timezone), settings)

    mcp = FastMCP("medical-records", instructions=INSTRUCTIONS, version="1.0.0")
    register_all(mcp, rt)

    @mcp.custom_route("/health", methods=["GET"])
    async def health(_: Request) -> JSONResponse:
        return JSONResponse({"status": "ok"})

    return mcp


def main() -> None:
    settings = Settings.from_env()
    mcp = build_server(settings)
    if settings.transport == "stdio":
        mcp.run(transport="stdio", show_banner=False)
    else:
        # Stateless streamable HTTP: endpoint is http://<host>:<port>/mcp
        mcp.run(transport="http", host=settings.host, port=settings.port, path="/mcp", stateless_http=True)


if __name__ == "__main__":
    main()
