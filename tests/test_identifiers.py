import pytest

from brasil_mcp.errors import InvalidInputError
from brasil_mcp.identifiers import check_document, parse_cep, parse_cnpj

# Synthetic numbers with valid check digits: they belong to nobody.
VALID_CPF = "52998224725"
VALID_CNPJ = "11222333000181"
VALID_ALNUM_CNPJ = "12ABC34501DE35"


@pytest.mark.parametrize("raw", ["11.222.333/0001-81", "11222333000181", " 11222333000181 "])
def test_parse_cnpj_accepts_masked_and_bare(raw: str) -> None:
    assert parse_cnpj(raw) == VALID_CNPJ


def test_parse_cnpj_accepts_alphanumeric() -> None:
    assert parse_cnpj("12.abc.345/01de-35") == VALID_ALNUM_CNPJ


@pytest.mark.parametrize("raw", ["11222333000180", "abc", "", "1" * 500, "../../etc"])
def test_parse_cnpj_rejects_with_fixed_message(raw: str) -> None:
    with pytest.raises(InvalidInputError) as exc:
        parse_cnpj(raw)
    assert exc.value.code == "invalid_cnpj"
    assert exc.value.message == "CNPJ inválido."


@pytest.mark.parametrize("raw", ["01001000", "01001-000"])
def test_parse_cep_accepts(raw: str) -> None:
    assert parse_cep(raw) == "01001000"


@pytest.mark.parametrize(
    "raw",
    [
        "0100100",
        "010010000",
        "01001-00a",
        "\u0660\u0661\u0660\u0660\u0661\u0660\u0660\u0660",
        "01001000/../x",
        "",
        "01001000\n",
    ],
)
def test_parse_cep_rejects(raw: str) -> None:
    with pytest.raises(InvalidInputError) as exc:
        parse_cep(raw)
    assert exc.value.code == "invalid_cep"


def test_valid_cpf_is_never_echoed() -> None:
    result = check_document("529.982.247-25")
    assert result.kind == "cpf"
    assert result.valid is True
    assert result.formatted is None
    assert VALID_CPF not in result.model_dump_json()


def test_invalid_cpf() -> None:
    result = check_document("52998224724")
    assert (result.kind, result.valid, result.formatted) == ("cpf", False, None)


def test_valid_cnpj_is_formatted() -> None:
    result = check_document(VALID_ALNUM_CNPJ.lower())
    assert (result.kind, result.valid, result.formatted) == ("cnpj", True, "12.ABC.345/01DE-35")


def test_invalid_cnpj() -> None:
    result = check_document("11.222.333/0001-80")
    assert (result.kind, result.valid, result.formatted) == ("cnpj", False, None)


@pytest.mark.parametrize("raw", ["123", "", "x" * 10_000, "1234567890123456"])
def test_unknown_shape(raw: str) -> None:
    result = check_document(raw)
    assert (result.kind, result.valid, result.formatted) == (None, False, None)


def test_cpf_with_unicode_digits_is_not_a_cpf() -> None:
    fullwidth = "".join(chr(0xFF10 + int(d)) for d in VALID_CPF)
    assert check_document(fullwidth).kind is None


def test_oversized_input_is_not_trimmed_into_a_valid_cpf() -> None:
    assert check_document(" " * 60 + VALID_CPF).valid is False
