import json
from typing import Any

import pytest
from mcp import Client
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import CallToolResult, TextContent

from brasil_mcp.errors import NotFoundError, UpstreamTimeoutError
from brasil_mcp.server import INSTRUCTIONS, _fixed_errors, build_server
from tests.fakes import FakeProvider

pytestmark = pytest.mark.anyio

EXPECTED_TOOLS = {
    "validate_document": (True, False),
    "lookup_cnpj": (True, True),
    "lookup_cep": (True, True),
    "national_holidays": (True, False),
    "is_business_day": (True, False),
}


async def call(provider: FakeProvider, tool: str, args: dict[str, Any]) -> CallToolResult:
    async with Client(build_server(provider, provider)) as client:
        return await client.call_tool(tool, args)


def text(result: CallToolResult) -> str:
    return "".join(c.text for c in result.content if isinstance(c, TextContent))


async def test_tool_list_is_frozen() -> None:
    """Names, annotations and descriptions change only on purpose (anti tool poisoning)."""
    async with Client(build_server(FakeProvider(), FakeProvider())) as client:
        tools = (await client.list_tools()).tools
    got = {
        t.name: (t.annotations.read_only_hint, t.annotations.open_world_hint)
        for t in tools
        if t.annotations
    }
    assert got == EXPECTED_TOOLS
    for tool in tools:
        assert tool.description
        assert len(tool.description) < 400
        assert tool.annotations is not None
        assert tool.annotations.destructive_hint is False
        for marker in ("<", "ignore", "IMPORTANT", "http", "system"):
            assert marker not in tool.description
        # Every argument is a plain string or integer: the server validates it
        # itself, so a bad value is never echoed back by a schema error.
        for prop in tool.input_schema["properties"].values():
            assert prop["type"] in {"string", "integer"}
            assert "pattern" not in prop
            assert "maxLength" in prop or prop["type"] == "integer"


async def test_instructions_are_static() -> None:
    server = build_server(FakeProvider(), FakeProvider())
    assert server.instructions == INSTRUCTIONS


async def test_lookup_cnpj_validates_before_calling_provider() -> None:
    provider = FakeProvider()
    result = await call(provider, "lookup_cnpj", {"cnpj": "11.222.333/0001-81"})
    assert not result.is_error
    assert result.structured_content is not None
    assert result.structured_content["legal_name"] == "EMPRESA EXEMPLO LTDA"
    assert provider.cnpjs == ["11222333000181"]


async def test_invalid_cnpj_never_reaches_provider_nor_echoes() -> None:
    provider = FakeProvider()
    result = await call(provider, "lookup_cnpj", {"cnpj": "99.999.999/9999-11"})
    assert result.is_error
    assert text(result).endswith(": CNPJ inválido.")
    assert provider.cnpjs == []


async def test_lookup_cep() -> None:
    provider = FakeProvider()
    result = await call(provider, "lookup_cep", {"cep": "01001-000"})
    assert not result.is_error
    assert result.structured_content is not None
    assert result.structured_content["city"] == "São Paulo"
    assert provider.ceps == ["01001000"]


async def test_invalid_cep() -> None:
    provider = FakeProvider()
    result = await call(provider, "lookup_cep", {"cep": "http://169.254.169.254/"})
    assert result.is_error
    assert "169.254" not in text(result)
    assert provider.ceps == []


@pytest.mark.parametrize("error", [NotFoundError(), UpstreamTimeoutError()])
async def test_domain_errors_become_fixed_messages(error: Exception) -> None:
    result = await call(FakeProvider(error), "lookup_cep", {"cep": "01001000"})
    assert result.is_error
    assert text(result) == f"Error executing tool lookup_cep: {error}"


async def test_unexpected_errors_leak_nothing() -> None:
    secret = RuntimeError("token=abc123 at C:/Users/someone/app.py")
    result = await call(FakeProvider(secret), "lookup_cnpj", {"cnpj": "11222333000181"})
    assert result.is_error
    assert "abc123" not in text(result)
    assert "Users" not in text(result)


async def test_validate_document_does_not_echo_cpf() -> None:
    result = await call(FakeProvider(), "validate_document", {"document": "529.982.247-25"})
    assert not result.is_error
    assert result.structured_content == {"kind": "cpf", "valid": True, "formatted": None}
    assert "529" not in json.dumps(result.model_dump(mode="json"))


async def test_national_holidays() -> None:
    result = await call(FakeProvider(), "national_holidays", {"year": 2026})
    assert result.structured_content is not None
    assert result.structured_content["year"] == 2026
    assert len(result.structured_content["holidays"]) == 14


async def test_national_holidays_out_of_range() -> None:
    result = await call(FakeProvider(), "national_holidays", {"year": 3000})
    assert result.is_error
    assert text(result).endswith(": Ano fora da faixa suportada (1980 a 2199).")


async def test_is_business_day() -> None:
    result = await call(FakeProvider(), "is_business_day", {"date": "2026-04-21"})
    assert result.structured_content is not None
    assert result.structured_content["is_business_day"] is False
    assert result.structured_content["holiday"]["name"] == "Tiradentes"


@pytest.mark.parametrize(
    "raw", ["21/04/2026", "2026-02-30", "2026-04-21T0", "", "20260421", "2026-4-21"]
)
async def test_is_business_day_rejects_bad_dates(raw: str) -> None:
    result = await call(FakeProvider(), "is_business_day", {"date": raw})
    assert result.is_error
    assert text(result).endswith("Data inválida: use o formato AAAA-MM-DD, como 2026-04-21.")


async def test_oversized_argument_is_rejected_without_echo() -> None:
    huge = "9" * 5000
    result = await call(FakeProvider(), "lookup_cnpj", {"cnpj": huge})
    assert result.is_error
    assert huge[:100] not in text(result)


@pytest.mark.parametrize(
    ("tool", "args", "field"),
    [
        ("national_holidays", {"year": "52998224725x"}, "year"),
        ("validate_document", {"document": 52998224725}, "document"),
        ("validate_document", {"cpf": "52998224725"}, "document"),
        ("is_business_day", {"date": "52998224725" * 3}, "date"),
    ],
)
async def test_schema_errors_name_the_field_without_echo(
    tool: str, args: dict[str, Any], field: str
) -> None:
    result = await call(FakeProvider(), tool, args)
    assert result.is_error
    assert "52998224725" not in text(result)
    assert text(result) == (
        f"Argumentos inválidos: {field}. Confira o formato na descrição da ferramenta."
    )


async def test_unknown_tool_still_fails() -> None:
    result = await call(FakeProvider(), "drop_tables", {})
    assert result.is_error


async def test_domain_error_hides_its_chain() -> None:
    @_fixed_errors
    async def failing() -> None:
        raise NotFoundError

    with pytest.raises(ToolError) as exc:
        await failing()
    assert str(exc.value) == NotFoundError.message
    assert exc.value.__cause__ is None
    assert exc.value.__suppress_context__ is True
