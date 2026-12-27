"""Real Streamable HTTP MCP client used by the Genie agent to call /mcp with user Bearer auth."""

from contextlib import asynccontextmanager
import json
from typing import Any, AsyncIterator

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.config import get_settings


class TwiggyMCPClient:
    """Thin async wrapper around the official MCP Python Streamable HTTP client."""

    def __init__(self, session: ClientSession) -> None:
        self.session = session

    async def list_tools(self) -> list[Any]:
        resp = await self.session.list_tools()
        return list(resp.tools)

    async def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        result = await self.session.call_tool(tool_name, arguments)
        if getattr(result, "structuredContent", None) is not None:
            sc = result.structuredContent
            if isinstance(sc, dict):
                return sc
        if result.content:
            first = result.content[0]
            text = getattr(first, "text", None)
            if text:
                try:
                    parsed = json.loads(text)
                    if isinstance(parsed, dict):
                        return parsed
                    return {"ok": not bool(result.isError), "result": parsed}
                except json.JSONDecodeError:
                    return {"ok": not bool(result.isError), "text": text}
        return {"ok": not bool(result.isError)}


@asynccontextmanager
async def connect_mcp(bearer_token: str, url: str | None = None) -> AsyncIterator[TwiggyMCPClient]:
    """Open an authenticated MCP Streamable HTTP session to /mcp."""
    target = url or get_settings().mcp_server_url
    headers = {"Authorization": f"Bearer {bearer_token}"}
    async with streamablehttp_client(target, headers=headers) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            yield TwiggyMCPClient(session)
