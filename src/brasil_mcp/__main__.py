"""Command-line entry point: ``brasil-mcp`` (or ``python -m brasil_mcp``).

The transport is a small protocol so the server never depends on how it is
served. Only stdio ships: it is what Claude Desktop and Claude Code launch,
and it opens no network port.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from typing import Protocol

import anyio
from mcp.server.mcpserver import MCPServer

from . import __version__
from .brasilapi import BrasilApiClient
from .server import build_server


class Transport(Protocol):
    async def serve(self, server: MCPServer) -> None: ...


class StdioTransport:
    """JSON-RPC over stdin/stdout. Logs go to stderr, never stdout."""

    async def serve(self, server: MCPServer) -> None:
        await server.run_stdio_async()  # pragma: no cover - exercised in a subprocess


async def _serve(transport: Transport) -> None:
    api = BrasilApiClient()
    try:
        await transport.serve(build_server(api, api))
    finally:
        await api.aclose()


def main(argv: Sequence[str] | None = None, *, transport: Transport | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="brasil-mcp", description="Servidor MCP com dados públicos do Brasil (stdio)."
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.parse_args(argv)
    anyio.run(_serve, transport or StdioTransport())
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
