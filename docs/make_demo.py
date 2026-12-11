"""Render docs/demo.gif from real tool calls on the brasil-mcp server.

Run from the repository root:

    uv run --with "pillow>=11" python docs/make_demo.py

The server runs in-process with its real BrasilAPI adapter; only the network
is replaced by a stub that serves synthetic data, so the GIF is reproducible
and shows no real company. Pillow is needed here only.
"""

from __future__ import annotations

import json
import sys
import textwrap
from pathlib import Path
from typing import Any

import anyio
import httpx
from mcp import Client
from mcp_types import TextContent
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from brasil_mcp.brasilapi import BrasilApiClient
from brasil_mcp.server import build_server

OUTPUT = Path(__file__).with_name("demo.gif")
WIDTH, MARGIN, LINE, FONT_SIZE, ROWS = 900, 16, 20, 15, 30
INK = {"text": (222, 224, 230), "cmd": (110, 170, 240), "ok": (120, 200, 120)}
INK["err"] = (240, 100, 100)

COMPANY = {
    "cnpj": "11222333000181",
    "razao_social": "MARIA EXEMPLO 52998224725",
    "nome_fantasia": "DOCES DA MARIA",
    "descricao_situacao_cadastral": "ATIVA",
    "data_inicio_atividade": "2019-03-11",
    "codigo_natureza_juridica": 2135,
    "natureza_juridica": "Empresário (Individual)",
    "porte": "MICRO EMPRESA",
    "cnae_fiscal": 1091102,
    "cnae_fiscal_descricao": "Fabricação de produtos de padaria e confeitaria",
    "logradouro": "RUA DA CASA DELA",
    "numero": "10",
    "bairro": "CENTRO",
    "municipio": "CAMPINAS",
    "uf": "SP",
    "cep": "13010000",
    "identificador_matriz_filial": 1,
    "email": "maria@example.com",
    "qsa": [{"nome_socio": "MARIA EXEMPLO"}],
}
ADDRESS = {
    "cep": "01001000",
    "state": "SP",
    "city": "São Paulo",
    "neighborhood": "Sé",
    "street": "Praça da Sé",
    "ibge": {"city": "3550308"},
}
STEPS: list[tuple[str, dict[str, Any]]] = [
    ("lookup_cnpj", {"cnpj": "11.222.333/0001-81"}),
    ("lookup_cep", {"cep": "01001-000"}),
    ("validate_document", {"document": "529.982.247-25"}),
    ("is_business_day", {"date": "2026-11-20"}),
    ("lookup_cnpj", {"cnpj": "11.222.333/0001-80"}),
]


def stub(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json=COMPANY if "/cnpj/" in request.url.path else ADDRESS)


async def transcript() -> list[list[tuple[str, str]]]:
    api = BrasilApiClient(transport=httpx.MockTransport(stub))
    screens = []
    async with Client(build_server(api, api)) as client:
        for tool, args in STEPS:
            result = await client.call_tool(tool, args)
            lines = [("cmd", f"> {tool}({json.dumps(args, ensure_ascii=False)})")]
            if result.is_error:
                body = "".join(c.text for c in result.content if isinstance(c, TextContent))
                lines += [("err", line) for line in textwrap.wrap(body, 88)]
            else:
                dumped = json.dumps(result.structured_content, ensure_ascii=False, indent=2)
                lines += [("ok", line) for line in dumped.splitlines()]
            screens.append(lines[:ROWS])
    await api.aclose()
    return screens


def font() -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("DejaVuSansMono.ttf", "consola.ttf", "Menlo.ttc"):
        try:
            return ImageFont.truetype(name, FONT_SIZE)
        except OSError:
            continue
    return ImageFont.load_default()


def render(
    lines: list[tuple[str, str]], face: ImageFont.FreeTypeFont | ImageFont.ImageFont
) -> Image.Image:
    image = Image.new("RGB", (WIDTH, MARGIN * 2 + LINE * ROWS), (24, 26, 33))
    draw = ImageDraw.Draw(image)
    for row, (kind, text) in enumerate(lines):
        draw.text((MARGIN, MARGIN + row * LINE), text, font=face, fill=INK[kind])
    return image


def main() -> None:
    face = font()
    frames = [render(screen, face) for screen in anyio.run(transcript)]
    frames[0].save(OUTPUT, save_all=True, append_images=frames[1:], duration=3200, loop=0)
    print(f"wrote {OUTPUT} ({len(frames)} frames)")


if __name__ == "__main__":
    main()
