from datetime import date

import pytest

from brasil_mcp.errors import InvalidInputError
from brasil_mcp.holidays import FIRST_YEAR, LAST_YEAR, business_day, easter, national_holidays


@pytest.mark.parametrize(
    ("year", "expected"),
    [
        (1980, date(1980, 4, 6)),
        (2000, date(2000, 4, 23)),
        (2019, date(2019, 4, 21)),
        (2024, date(2024, 3, 31)),
        (2025, date(2025, 4, 20)),
        (2026, date(2026, 4, 5)),
        (2038, date(2038, 4, 25)),  # latest possible Easter
        (2285, date(2285, 3, 22)),  # earliest possible Easter
    ],
)
def test_easter_matches_published_dates(year: int, expected: date) -> None:
    assert easter(year) == expected


def test_2026_calendar_is_complete_and_sorted() -> None:
    got = [(h.date, h.name, h.kind) for h in national_holidays(2026)]
    assert got == [
        (date(2026, 1, 1), "Confraternização Universal", "national"),
        (date(2026, 2, 16), "Carnaval", "optional"),
        (date(2026, 2, 17), "Carnaval", "optional"),
        (date(2026, 2, 18), "Quarta-feira de Cinzas", "optional"),
        (date(2026, 4, 3), "Sexta-feira Santa", "national"),
        (date(2026, 4, 21), "Tiradentes", "national"),
        (date(2026, 5, 1), "Dia do Trabalho", "national"),
        (date(2026, 6, 4), "Corpus Christi", "optional"),
        (date(2026, 9, 7), "Independência do Brasil", "national"),
        (date(2026, 10, 12), "Nossa Senhora Aparecida", "national"),
        (date(2026, 11, 2), "Finados", "national"),
        (date(2026, 11, 15), "Proclamação da República", "national"),
        (date(2026, 11, 20), "Dia Nacional de Zumbi e da Consciência Negra", "national"),
        (date(2026, 12, 25), "Natal", "national"),
    ]


def test_consciencia_negra_is_national_only_from_2024() -> None:
    # Lei 14.759/2023 made 20 November a national holiday starting in 2024.
    assert date(2023, 11, 20) not in {h.date for h in national_holidays(2023)}
    assert date(2024, 11, 20) in {h.date for h in national_holidays(2024)}


@pytest.mark.parametrize("year", [FIRST_YEAR - 1, LAST_YEAR + 1, -5, 10**9])
def test_year_out_of_range_is_rejected(year: int) -> None:
    with pytest.raises(InvalidInputError) as exc:
        national_holidays(year)
    assert exc.value.code == "invalid_year"
    assert str(year) not in exc.value.message


def test_bounds_are_accepted() -> None:
    assert national_holidays(FIRST_YEAR)
    assert national_holidays(LAST_YEAR)


def test_weekday_without_holiday_is_business_day() -> None:
    result = business_day(date(2026, 4, 22))
    assert result.is_business_day
    assert result.holiday is None
    assert result.weekend is False


def test_weekend_is_not_business_day() -> None:
    result = business_day(date(2026, 4, 25))  # Saturday
    assert not result.is_business_day
    assert result.weekend is True


def test_national_holiday_is_not_business_day() -> None:
    result = business_day(date(2026, 4, 21))
    assert not result.is_business_day
    assert result.holiday is not None
    assert result.holiday.name == "Tiradentes"


def test_optional_day_counts_as_business_day_but_is_reported() -> None:
    result = business_day(date(2026, 6, 4))
    assert result.is_business_day
    assert result.holiday is not None
    assert result.holiday.kind == "optional"


def test_business_day_checks_year_range() -> None:
    with pytest.raises(InvalidInputError):
        business_day(date(1, 1, 1))
