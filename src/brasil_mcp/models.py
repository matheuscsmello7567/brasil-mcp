"""Tool outputs: the contract this server promises, independent of BrasilAPI.

Only a curated set of fields is exposed (LGPD data minimisation). Partners
(QSA), e-mail and phone numbers are never returned; for individual
entrepreneurs the street-level address is dropped too, because it is often
the owner's home.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Holiday(_Model):
    date: date
    name: str
    kind: Literal["national", "optional"] = Field(
        description="national = feriado nacional; optional = ponto facultativo federal."
    )


class HolidayCalendar(_Model):
    year: int
    holidays: list[Holiday]


class BusinessDay(_Model):
    date: date
    is_business_day: bool
    weekend: bool
    holiday: Holiday | None = Field(
        default=None, description="Feriado ou ponto facultativo que cai na data, se houver."
    )


class DocumentCheck(_Model):
    kind: Literal["cpf", "cnpj"] | None = Field(
        description="Tipo reconhecido pelo tamanho; null quando não parece CPF nem CNPJ."
    )
    valid: bool
    formatted: str | None = Field(
        default=None,
        description="CNPJ formatado quando válido. CPF nunca é devolvido (dado pessoal).",
    )


class Activity(_Model):
    code: str
    description: str | None = None


class CompanyAddress(_Model):
    street: str | None = None
    number: str | None = None
    complement: str | None = None
    district: str | None = None
    city: str | None = None
    state: str | None = None
    cep: str | None = None


class Company(_Model):
    cnpj: str
    legal_name: str = Field(description="Razão social.")
    trade_name: str | None = Field(default=None, description="Nome fantasia.")
    status: str | None = Field(default=None, description="Situação cadastral.")
    opened_on: date | None = Field(default=None, description="Início de atividade.")
    legal_nature: str | None = Field(default=None, description="Natureza jurídica.")
    size: str | None = Field(default=None, description="Porte.")
    main_activity: Activity | None = Field(default=None, description="CNAE principal.")
    headquarters: bool | None = Field(default=None, description="Matriz (true) ou filial.")
    address: CompanyAddress
    individual_entrepreneur: bool = Field(
        default=False,
        description="Empresário individual: logradouro, número e complemento são omitidos.",
    )


class Address(_Model):
    cep: str
    state: str
    city: str
    district: str | None = None
    street: str | None = None
    ibge_city_code: str | None = None
