"""In-memory providers: the server tests never touch the network."""

from __future__ import annotations

from brasil_mcp.identifiers import Cep, Cnpj
from brasil_mcp.models import Address, Company, CompanyAddress

COMPANY = Company(
    cnpj="11222333000181",
    legal_name="EMPRESA EXEMPLO LTDA",
    status="ATIVA",
    address=CompanyAddress(city="SAO PAULO", state="SP"),
)
ADDRESS = Address(cep="01001000", state="SP", city="São Paulo", street="Praça da Sé")


class FakeProvider:
    """Answers with fixed data, or raises the error it was given."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.cnpjs: list[Cnpj] = []
        self.ceps: list[Cep] = []

    async def company(self, cnpj: Cnpj) -> Company:
        self.cnpjs.append(cnpj)
        if self.error:
            raise self.error
        return COMPANY

    async def address(self, cep: Cep) -> Address:
        self.ceps.append(cep)
        if self.error:
            raise self.error
        return ADDRESS
