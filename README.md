# brasil-mcp

[![CI](https://github.com/matheuscsmello7567/brasil-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/matheuscsmello7567/brasil-mcp/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

> **An [MCP](https://modelcontextprotocol.io) server that gives AI assistants (Claude Desktop,
> Claude Code and any other MCP client) Brazilian public data: companies by CNPJ, addresses
> by CEP, CPF/CNPJ validation and the national holiday calendar. Arguments are validated
> before any request goes out, answers carry no personal data, and errors are fixed,
> readable messages that never echo what was sent.**

![brasil-mcp answering a CNPJ lookup of an individual entrepreneur, a CEP, a CPF check, a holiday and an invalid CNPJ](docs/demo.gif)

<sub>The GIF is rendered by [`docs/make_demo.py`](docs/make_demo.py) from real tool calls on the
server, with BrasilAPI replaced by a stub that serves synthetic data.</sub>

## Tools

| Tool | What it does | Network |
|---|---|---|
| `lookup_cnpj` | Company: legal name, trade name, status, opening date, legal nature, size, main activity (CNAE), headquarters/branch and address. Numeric or **alphanumeric** CNPJ, with or without mask. | [BrasilAPI](https://brasilapi.com.br) |
| `lookup_cep` | Address: state, city, district, street and IBGE city code. `01001000` or `01001-000`. | BrasilAPI |
| `validate_document` | Whether a CPF or CNPJ is valid, offline. Returns the kind and, for a CNPJ, the formatted value. A CPF is never returned. | none |
| `national_holidays` | National holidays and federal *pontos facultativos* (Carnaval, Ash Wednesday, Corpus Christi) of a year from 1980 to 2199. | none |
| `is_business_day` | Whether a date (`YYYY-MM-DD`) is a business day nationwide: weekends and national holidays are not; a *ponto facultativo* is, and is reported. | none |

Every tool is annotated `readOnlyHint: true` and `destructiveHint: false`; only the two
BrasilAPI tools have `openWorldHint: true`. Results are structured JSON with an output schema.

### Example

Asking Claude *"A empresa 11.222.333/0001-81 está ativa? E dia 20/11/2026 é dia útil?"* makes
it call `lookup_cnpj` and `is_business_day`, then answer from the structured results.

## Run

Inspect the server in the browser with the official MCP Inspector (needs Node and
[uv](https://docs.astral.sh/uv/)):

```bash
npx @modelcontextprotocol/inspector uvx --from git+https://github.com/matheuscsmello7567/brasil-mcp@v0.1.0 brasil-mcp
```

### Plug into Claude Code

```bash
claude mcp add brasil -- uvx --from git+https://github.com/matheuscsmello7567/brasil-mcp@v0.1.0 brasil-mcp
```

Add `--scope user` to make it available in every project. Check with `claude mcp list`.

### Plug into Claude Desktop

Open *Settings → Developer → Edit Config* and add the server to `claude_desktop_config.json`
(on Windows it lives in `%APPDATA%\Claude\`, on macOS in `~/Library/Application Support/Claude/`):

```json
{
  "mcpServers": {
    "brasil": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/matheuscsmello7567/brasil-mcp@v0.1.0", "brasil-mcp"]
    }
  }
}
```

Restart Claude Desktop; the tools show up under the connector icon. If `uvx` is not found,
use its full path (`where uvx` on Windows, `which uvx` elsewhere).

Prerequisites: [uv](https://docs.astral.sh/uv/) (it installs Python 3.12+ when needed).
No API key, no configuration. The commands pin the `v0.1.0` tag, so an install never
picks up whatever is on `main`.

## Test

```bash
uv run pytest
```

118 tests, 100% line and branch coverage, no network: BrasilAPI is replaced by
`httpx.MockTransport` and the tools are called through the SDK's in-memory client. One test
spawns the real server as a subprocess and talks to it over stdio, as Claude Desktop does.
`uv run mypy` runs mypy in strict mode; lint and format run in pre-commit. CI also builds the
wheel and runs its `brasil-mcp` entry point in a clean environment, the way `uvx` installs it.
Every guard was checked by hand-made mutation (break the code, watch a test fail).

## Stack

- Python 3.12+ and the official [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) 2.x (`MCPServer`)
- [httpx](https://www.python-httpx.org) for BrasilAPI, [pydantic](https://docs.pydantic.dev) for inputs and outputs
- [br-docs-validator](https://github.com/matheuscsmello7567/br-docs-validator) (project 1 of this series) for CPF and CNPJ rules, as a direct
  git reference pinned to a commit: it is not on PyPI, so the name is never looked up on a registry
- Tests: pytest + anyio · Types: mypy strict · Lint: ruff · CI: GitHub Actions (Linux 3.12–3.14 and Windows)

## Technical decisions

- **Ports and adapters.** Tools depend on `CompanyProvider` and `AddressProvider` protocols
  ([`ports.py`](src/brasil_mcp/ports.py)), injected into `build_server`; the BrasilAPI adapter is
  the only module that imports httpx. The transport is a protocol too
  ([`__main__.py`](src/brasil_mcp/__main__.py)), so the server does not know how it is served.
- **stdio only.** It is what Claude Desktop and Claude Code launch, and it opens no port. A
  Streamable HTTP mode was left out on purpose: binding to `127.0.0.1` alone does not stop DNS
  rebinding, and nobody needs it yet.
- **No echo of rejected values.** The SDK reports a schema failure with pydantic's text, which
  repeats the input (a CPF typed in the wrong field ends up in the model's context and in
  logs). The server replaces it with the field names only, and every domain error is a fixed
  pt-BR message. Unexpected exceptions reach the client as a generic message; details stay in
  the stderr log.
- **Static tool metadata (anti tool poisoning).** Names, descriptions and instructions are
  constants, never built from fetched data. A test freezes the tool list, its annotations and
  the argument schemas, so a change to what the model is told is always a reviewed diff.
- **Upstream text is untrusted.** Every string from BrasilAPI is NFC-normalised and loses
  control, format and invisible combining characters (text hidden in variation selectors included), has whitespace collapsed and is capped at 200 characters before it reaches the
  model; results are structured JSON, never free text mixed with instructions.
- **LGPD data minimisation.** Partners (QSA), e-mail and phone are never returned. Any
  CPF-shaped number is removed from the legal name, and a trade name containing one is dropped.
  When the company is a natural person (legal natures 213-5, 401-4, 408-1, 409-0, 412-0, or a
  MEI) the street, number and complement are dropped too: that address is often the owner's
  home. `validate_document` never returns a CPF.
- **No SSRF surface.** The BrasilAPI host is a constant, redirects are not followed, and the
  URL path is built only from a CNPJ or CEP that passed validation (`[0-9A-Z]`). Bodies are
  read uncompressed up to 512 KiB, each request has a 5 s timeout and each call a 10 s deadline.
- **Holidays computed locally.** Easter by the Gregorian computus, fixed dates from federal law
  (Consciência Negra only from 2024, Lei 14.759/2023). No API to fail, and years outside
  1980–2199 are refused instead of answered wrong. State and city holidays are out of scope.
- **No cache, no retries.** A conversation makes a handful of calls; a BrasilAPI rate limit
  becomes a clear message for the model instead of hidden machinery.

## License

[MIT](LICENSE)
