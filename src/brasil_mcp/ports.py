"""The seams of the server. Tools depend on these protocols, never on httpx."""

from __future__ import annotations

from typing import Protocol

from .identifiers import Cep, Cnpj
from .models import Address, Company


class CompanyProvider(Protocol):
    """Where company registration data comes from (BrasilAPI in production)."""

    async def company(self, cnpj: Cnpj) -> Company: ...


class AddressProvider(Protocol):
    """Where postal code data comes from (BrasilAPI in production)."""

    async def address(self, cep: Cep) -> Address: ...
