"""Klien MCP sinkron untuk tool agen.

Setiap panggilan membuka sesi stdio baru ke mcp_server.server. Ini lebih lambat
(sekitar 0,5 sampai 1 detik per panggilan) daripada sesi yang tetap terbuka,
tetapi sederhana dan aman dipakai dari tool LangGraph yang sinkron.
"""
from __future__ import annotations

import asyncio
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import config


def _params() -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable, args=["-m", "mcp_server.server"], cwd=str(config.ROOT), env=dict(os.environ)
    )


async def _call(name: str, args: dict) -> tuple[bool, str]:
    async with stdio_client(_params()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(name, args)
    text = "\n".join(getattr(c, "text", "") for c in result.content)
    return bool(result.isError), text


def call_tool(name: str, args: dict) -> str:
    """Panggil tool MCP. Error dari server dikembalikan sebagai teks supaya agen bisa bereaksi."""
    is_error, text = asyncio.run(_call(name, args))
    return f"ERROR: {text}" if is_error else text


async def list_tools() -> list[str]:
    async with stdio_client(_params()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            return [t.name for t in (await session.list_tools()).tools]
