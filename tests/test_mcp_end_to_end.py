"""Drives the real MCP server the way an AI client does (list tools, call tools, read errors)."""
from __future__ import annotations

import asyncio

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from conftest import TODAY, FixedClock
from medrec.server import build_server


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def mcp(settings):
    return build_server(settings, clock=FixedClock(TODAY))


def test_full_conversation_flow(mcp):
    async def scenario():
        async with Client(mcp) as c:
            names = {t.name for t in await c.list_tools()}
            assert {"add_payment", "get_treatment_summary", "search_documents"} <= names and len(names) == 19

            await c.call_tool("create_treatment", {
                "name": "Knee ligament repair", "primary_doctor": "Dr. Ravi", "estimated_total_cost": 6000})
            await c.call_tool("add_visit", {
                "treatment": "knee", "date": "today", "summary": "Post-op review", "next_follow_up": "2026-12-20"})
            r = await c.call_tool("add_payment", {
                "treatment": "knee", "date": "today", "amount": 1500, "description": "Consultation", "method": "UPI"})
            assert r.data.summary.total_paid == 1500.0

            s = await c.call_tool("get_treatment_summary", {"treatment": "knee"})
            assert s.data.payments.estimated_balance_remaining == 4500.0
            assert str(s.data.next_follow_up) == "2026-12-20"
            assert s.data.visits[0].doctor == "Dr. Ravi"

            today = await c.call_tool("get_current_date", {})
            assert today.data == "2026-12-07"
    run(scenario())


def test_business_errors_reach_the_client_as_readable_messages(mcp):
    async def scenario():
        async with Client(mcp) as c:
            with pytest.raises(ToolError, match="no treatments yet"):
                await c.call_tool("get_treatment_summary", {"treatment": "knee"})
            await c.call_tool("create_treatment", {"name": "Knee"})
            with pytest.raises(ToolError, match="yyyy-MM-dd"):
                await c.call_tool("add_visit", {"treatment": "knee", "date": "7th Dec"})
            with pytest.raises(ToolError):   # schema-level validation (amount must be > 0)
                await c.call_tool("add_payment", {"treatment": "knee", "date": "today", "amount": -5})
    run(scenario())


def test_tool_annotations_mark_read_and_destructive_tools(mcp):
    async def scenario():
        async with Client(mcp) as c:
            by_name = {t.name: t for t in await c.list_tools()}
            assert by_name["list_treatments"].annotations.read_only_hint is True
            assert by_name["delete_payment"].annotations.destructive_hint is True
            assert by_name["add_payment"].annotations is None or not by_name["add_payment"].annotations.read_only_hint
    run(scenario())
