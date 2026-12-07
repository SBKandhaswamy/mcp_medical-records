from __future__ import annotations

from fastmcp import FastMCP

from . import documents, payments, treatments, visits
from ._common import Runtime


def register_all(mcp: FastMCP, rt: Runtime) -> None:
    for module in (treatments, visits, payments, documents):
        module.register(mcp, rt)
