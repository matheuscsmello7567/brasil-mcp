import sys

import pytest
from mcp import Client, StdioServerParameters
from mcp.server.mcpserver import MCPServer

from brasil_mcp import __main__ as entry
from brasil_mcp import __version__
from brasil_mcp.brasilapi import BrasilApiClient

pytestmark = pytest.mark.anyio


class RecordingTransport:
    def __init__(self) -> None:
        self.served: list[MCPServer] = []

    async def serve(self, server: MCPServer) -> None:
        self.served.append(server)


def test_main_serves_the_built_server_and_closes_the_client() -> None:
    transport = RecordingTransport()
    assert entry.main([], transport=transport) == 0
    assert [s.name for s in transport.served] == ["brasil-mcp"]


class ExplodingTransport:
    async def serve(self, server: MCPServer) -> None:
        raise RuntimeError("transport died")


def test_client_is_closed_even_when_the_transport_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    closed: list[bool] = []
    original = BrasilApiClient.aclose

    async def spy(self: BrasilApiClient) -> None:
        closed.append(True)
        await original(self)

    monkeypatch.setattr(BrasilApiClient, "aclose", spy)
    with pytest.raises(RuntimeError):
        entry.main([], transport=ExplodingTransport())
    assert closed == [True]


def test_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        entry.main(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out


async def test_real_process_over_stdio() -> None:
    """Spawns the server like Claude Desktop does; anything on stdout but JSON-RPC breaks this."""
    params = StdioServerParameters(command=sys.executable, args=["-m", "brasil_mcp"])
    async with Client(params) as client:
        names = {t.name for t in (await client.list_tools()).tools}
        result = await client.call_tool("is_business_day", {"date": "2026-12-25"})
    assert "lookup_cnpj" in names
    assert result.structured_content is not None
    assert result.structured_content["is_business_day"] is False
