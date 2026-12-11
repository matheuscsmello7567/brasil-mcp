"""Input validation. Only values that went through here ever reach a URL.

``Cnpj`` and ``Cep`` are distinct types, so mypy refuses a raw ``str`` where
one of them is expected and the BrasilAPI adapter cannot get unchecked input.
"""

from __future__ import annotations

import re
from typing import NewType

from br_docs_validator import MAX_INPUT_LENGTH, InvalidDocumentError, cnpj, cpf

from .errors import InvalidInputError
from .models import DocumentCheck

Cnpj = NewType("Cnpj", str)
"""14 characters of ``[0-9A-Z]`` (two check digits), no mask."""

Cep = NewType("Cep", str)
"""Exactly 8 ASCII digits, no mask."""

# [0-9], not \d: \d also matches Arabic-Indic and full-width digits.
_CEP = re.compile(r"[0-9]{5}-?[0-9]{3}")
_MASK = str.maketrans("", "", ".-/ ")
_CPF_LENGTH = 11
_CNPJ_LENGTH = 14


def parse_cnpj(raw: str) -> Cnpj:
    """Validate a numeric or alphanumeric CNPJ, with or without mask."""
    try:
        return Cnpj(cnpj.normalize(raw))
    except InvalidDocumentError:
        raise InvalidInputError("invalid_cnpj", "CNPJ inválido.") from None


def parse_cep(raw: str) -> Cep:
    """Validate a CEP written as ``01001000`` or ``01001-000``."""
    if not _CEP.fullmatch(raw):
        raise InvalidInputError("invalid_cep", "CEP inválido: use 8 dígitos, como 01001-000.")
    return Cep(raw.replace("-", ""))


def check_document(raw: str) -> DocumentCheck:
    """Tell whether ``raw`` is a valid CPF or CNPJ. A CPF is never echoed back."""
    if len(raw) > MAX_INPUT_LENGTH:
        return DocumentCheck(kind=None, valid=False)
    bare = raw.strip().translate(_MASK).upper()
    if len(bare) == _CPF_LENGTH and bare.isascii() and bare.isdigit():
        return DocumentCheck(kind="cpf", valid=cpf.is_valid(bare))
    if len(bare) == _CNPJ_LENGTH:
        if cnpj.is_valid(bare):
            return DocumentCheck(kind="cnpj", valid=True, formatted=cnpj.format(bare))
        return DocumentCheck(kind="cnpj", valid=False)
    return DocumentCheck(kind=None, valid=False)
