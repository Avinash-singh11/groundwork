"""A blocking (sync) MCP client for the agent.

The MCP SDK's Client is async; the agent graph and the API's answer stream are plain sync code on worker threads.
anyio's blocking portal runs an event loop in its own thread, and every call is handed to it from any thread:
  with ToolClient("http://mcp:8001/mcp") as tools:
      tools.call_many([("search_chat", {"query": "..."}), ("search_email", {"query": "..."})])  # in parallel
One MCP session per question: opened when the question starts, closed when its answer ends.
Tests pass the MCPServer object itself instead of a URL: the SDK then connects in-process, no network.
"""
import json
from typing import Any

import anyio
from anyio.from_thread import start_blocking_portal
from mcp import Client


class ToolError(Exception):
    """The server ran the tool and it failed (bad arguments, database error)."""


def _result(res) -> dict:
    text = "".join(getattr(c, "text", "") for c in res.content)
    if res.is_error:
        raise ToolError(text[:300] or "tool failed")
    if res.structured_content is not None:
        return res.structured_content
    return json.loads(text)  # a tool returning a dict sends it as JSON text


class ToolClient:
    def __init__(self, server: Any, timeout_s: float = 20.0) -> None:
        self.server, self.timeout_s = server, timeout_s
        self._portal_cm = self._client_cm = None

    def __enter__(self) -> "ToolClient":
        self._portal_cm = start_blocking_portal()
        self.portal = self._portal_cm.__enter__()
        try:
            self._client_cm = self.portal.wrap_async_context_manager(
                Client(self.server, read_timeout_seconds=self.timeout_s))
            self.client = self._client_cm.__enter__()
        except BaseException:
            self._portal_cm.__exit__(None, None, None)
            raise
        return self

    def __exit__(self, *exc) -> None:
        try:
            self._client_cm.__exit__(None, None, None)
        finally:
            self._portal_cm.__exit__(None, None, None)

    def list_tools(self) -> list[dict]:
        res = self.portal.call(self.client.list_tools)
        return [{"name": t.name, "description": t.description or "", "input_schema": t.input_schema}
                for t in res.tools]

    def call(self, name: str, arguments: dict) -> dict:
        res = self.call_many([(name, arguments)])[0]
        if isinstance(res, Exception):
            raise res
        return res

    def call_many(self, calls: list[tuple[str, dict]]) -> list[dict | Exception]:
        """Run the calls at the same time. Each slot holds the tool's result, or the exception it raised
        (one failed search must not lose the others)."""
        async def run_all() -> list[dict | Exception]:
            out: list[dict | Exception] = [ToolError("not run")] * len(calls)

            async def one(i: int, name: str, args: dict) -> None:
                try:
                    out[i] = _result(await self.client.call_tool(name, args))
                except Exception as e:  # noqa: BLE001 - returned to the caller, recorded on the trace
                    out[i] = e

            async with anyio.create_task_group() as tg:
                for i, (name, args) in enumerate(calls):
                    tg.start_soon(one, i, name, args)
            return out

        return self.portal.call(run_all)
