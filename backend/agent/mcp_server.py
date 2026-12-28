"""MCP server (stdio): lets Huawei CodeArts Agent, or any MCP client, use MicroFlow's read-only tools.

    python -m backend.agent.mcp_server

It exposes only the calculation tools, never the draft tools, and works on the bundled synthetic business.
Protocol: JSON-RPC 2.0, one message per line, https://modelcontextprotocol.io/specification
"""
from __future__ import annotations

import json
import sys
from typing import Any, TextIO

from .guard import validate_args
from .tools import READ_TOOLS, AgentContext

PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
_BY_NAME = {t.name: t for t in READ_TOOLS}


class Server:
    def __init__(self, load_context=None):
        self._load, self._ctx = load_context or _sample_context, None

    def handle(self, message: Any) -> dict | None:
        """Answer one JSON-RPC message. Notifications return None."""
        if not isinstance(message, dict) or "method" not in message:
            return _error(None, -32600, "Invalid request")
        rid, method, params = message.get("id"), message["method"], message.get("params") or {}
        if rid is None:
            return None
        if method == "initialize":
            wanted = params.get("protocolVersion")
            return _ok(rid, {"protocolVersion": wanted if wanted in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0], "capabilities": {"tools": {}},
                             "serverInfo": {"name": "microflow-ai", "version": "0.2.0"},
                             "instructions": "Read-only cash-flow tools for one synthetic Egyptian business. Amounts are in EGP."})
        if method == "ping":
            return _ok(rid, {})
        if method == "tools/list":
            return _ok(rid, {"tools": [{"name": t.name, "description": t.description, "inputSchema": t.parameters,
                                        "annotations": {"readOnlyHint": True}} for t in READ_TOOLS]})
        if method == "tools/call":
            tool = _BY_NAME.get(params.get("name"))
            if tool is None:
                return _error(rid, -32602, f"Unknown tool: {params.get('name')}")
            try:
                self._ctx = self._ctx or self._load()
                result = tool.run(self._ctx, validate_args(tool.parameters, params.get("arguments") or {}))
                return _ok(rid, {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False, default=str)}], "isError": False})
            except ValueError as exc:
                return _ok(rid, {"content": [{"type": "text", "text": str(exc)}], "isError": True})
        return _error(rid, -32601, f"Method not found: {method}")


def _ok(rid: Any, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def _error(rid: Any, code: int, text: str) -> dict:
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": text}}


def _sample_context() -> AgentContext:
    from ..analysis import sample_analysis
    return AgentContext(sample_analysis(), "Al-Nour Bakery Supplies")


def serve(source: TextIO, sink: TextIO) -> None:
    server = Server()
    for line in source:
        if not line.strip():
            continue
        try:
            reply = server.handle(json.loads(line))
        except json.JSONDecodeError:
            reply = _error(None, -32700, "Parse error")
        if reply is not None:
            sink.write(json.dumps(reply, ensure_ascii=False) + "\n")
            sink.flush()


if __name__ == "__main__":
    for stream in (sys.stdin, sys.stdout):  # Windows consoles default to a legacy code page
        stream.reconfigure(encoding="utf-8")
    serve(sys.stdin, sys.stdout)
