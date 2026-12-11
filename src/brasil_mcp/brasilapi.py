"""BrasilAPI adapter: the only module that talks to the network.

SSRF guards: the host is a constant, redirects are never followed and the
path is built only from a ``Cnpj``/``Cep`` that already passed validation.
The body is read in chunks up to a hard limit, each call has a total
deadline, and every upstream string is sanitised before it reaches the
model: upstream text is untrusted input (it could carry prompt injection).
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import date
from typing import Annotated, Any

import anyio
import httpx
from pydantic import BaseModel, BeforeValidator, ConfigDict, ValidationError

from .errors import (
    NotFoundError,
    UpstreamBadPayloadError,
    UpstreamRateLimitedError,
    UpstreamRejectedError,
    UpstreamTimeoutError,
    UpstreamUnavailableError,
)
from .identifiers import Cep, Cnpj
from .models import Activity, Address, Company, CompanyAddress

BASE_URL = "https://brasilapi.com.br/api"
#: A company answer is ~10 KB; anything this large is not a real answer.
MAX_BODY_BYTES = 512 * 1024
#: Longest string handed to the model; real names and streets are far shorter.
MAX_TEXT = 200
DEFAULT_DEADLINE = 10.0
_TIMEOUT = httpx.Timeout(5.0)
#: Natureza jurídica 213-5, "Empresário (Individual)": the company is a person.
_INDIVIDUAL_NATURE = 2135
#: An individual's legal name is the owner's name followed by the owner's CPF.
_TRAILING_CPF = re.compile(r"\s+[0-9]{3}\.?[0-9]{3}\.?[0-9]{3}-?[0-9]{2}$")
_SPACES = re.compile(r"\s+")


def _clean(value: object) -> object:
    """Drop control/format characters, collapse whitespace, cap length; blank -> None."""
    if not isinstance(value, str):
        return value
    printable = "".join(
        " " if unicodedata.category(c).startswith(("C", "Z")) else c for c in value
    )
    text = _SPACES.sub(" ", printable).strip()[:MAX_TEXT].strip()
    return text or None


Text = Annotated[str | None, BeforeValidator(_clean)]
RequiredText = Annotated[str, BeforeValidator(_clean)]


class _Upstream(BaseModel):
    model_config = ConfigDict(extra="ignore")


class _UpstreamCompany(_Upstream):
    cnpj: RequiredText
    razao_social: RequiredText
    nome_fantasia: Text = None
    descricao_situacao_cadastral: Text = None
    data_inicio_atividade: Annotated[date | None, BeforeValidator(_clean)] = None
    codigo_natureza_juridica: int | None = None
    natureza_juridica: Text = None
    porte: Text = None
    cnae_fiscal: int | None = None
    cnae_fiscal_descricao: Text = None
    descricao_tipo_de_logradouro: Text = None
    logradouro: Text = None
    numero: Text = None
    complemento: Text = None
    bairro: Text = None
    municipio: Text = None
    uf: Text = None
    cep: Text = None
    identificador_matriz_filial: int | None = None
    opcao_pelo_mei: bool | None = None

    def to_company(self) -> Company:
        individual = (
            self.codigo_natureza_juridica == _INDIVIDUAL_NATURE or self.opcao_pelo_mei is True
        )
        street = " ".join(p for p in (self.descricao_tipo_de_logradouro, self.logradouro) if p)
        activity = None
        if self.cnae_fiscal is not None:
            activity = Activity(code=str(self.cnae_fiscal), description=self.cnae_fiscal_descricao)
        headquarters = None
        if self.identificador_matriz_filial in (1, 2):
            headquarters = self.identificador_matriz_filial == 1
        return Company(
            cnpj=self.cnpj,
            legal_name=_TRAILING_CPF.sub("", self.razao_social),
            trade_name=self.nome_fantasia,
            status=self.descricao_situacao_cadastral,
            opened_on=self.data_inicio_atividade,
            legal_nature=self.natureza_juridica,
            size=self.porte,
            main_activity=activity,
            headquarters=headquarters,
            individual_entrepreneur=individual,
            address=CompanyAddress(
                street=None if individual else street or None,
                number=None if individual else self.numero,
                complement=None if individual else self.complemento,
                district=self.bairro,
                city=self.municipio,
                state=self.uf,
                cep=self.cep,
            ),
        )


class _Ibge(_Upstream):
    city: Text = None


class _UpstreamAddress(_Upstream):
    cep: RequiredText
    state: RequiredText
    city: RequiredText
    neighborhood: Text = None
    street: Text = None
    ibge: _Ibge | None = None

    def to_address(self) -> Address:
        return Address(
            cep=self.cep,
            state=self.state,
            city=self.city,
            district=self.neighborhood,
            street=self.street,
            ibge_city_code=self.ibge.city if self.ibge else None,
        )


class BrasilApiClient:
    """Implements ``CompanyProvider`` and ``AddressProvider`` over BrasilAPI."""

    def __init__(
        self,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        deadline: float = DEFAULT_DEADLINE,
    ) -> None:
        self._deadline = deadline
        self._http = httpx.AsyncClient(
            base_url=BASE_URL,
            timeout=_TIMEOUT,
            follow_redirects=False,
            transport=transport,
            headers={"User-Agent": "brasil-mcp"},
        )

    async def company(self, cnpj: Cnpj) -> Company:
        payload = await self._get_json(f"/cnpj/v1/{cnpj}")
        return _parse(_UpstreamCompany, payload).to_company()

    async def address(self, cep: Cep) -> Address:
        payload = await self._get_json(f"/cep/v2/{cep}")
        return _parse(_UpstreamAddress, payload).to_address()

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _get_json(self, path: str) -> Any:
        try:
            with anyio.fail_after(self._deadline):
                body = await self._read(path)
        except (TimeoutError, httpx.TimeoutException):
            raise UpstreamTimeoutError from None
        except httpx.HTTPError:
            raise UpstreamUnavailableError from None
        try:
            return json.loads(body)
        except ValueError:
            raise UpstreamBadPayloadError from None

    async def _read(self, path: str) -> bytes:
        # identity: a compressed body would be inflated before the size check.
        async with self._http.stream(
            "GET", path, headers={"Accept-Encoding": "identity"}
        ) as response:
            _raise_for_status(response.status_code)
            if response.headers.get("Content-Encoding", "identity") != "identity":
                raise UpstreamBadPayloadError
            body = bytearray()
            async for chunk in response.aiter_bytes():
                body += chunk
                if len(body) > MAX_BODY_BYTES:
                    raise UpstreamBadPayloadError
            return bytes(body)


def _raise_for_status(status: int) -> None:
    if status == httpx.codes.OK:
        return
    if status == httpx.codes.NOT_FOUND:
        raise NotFoundError
    if status == httpx.codes.BAD_REQUEST:
        raise UpstreamRejectedError
    if status == httpx.codes.TOO_MANY_REQUESTS:
        raise UpstreamRateLimitedError
    raise UpstreamUnavailableError


def _parse[M: _Upstream](model: type[M], payload: Any) -> M:
    try:
        return model.model_validate(payload)
    except ValidationError:
        raise UpstreamBadPayloadError from None
