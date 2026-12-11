"""Brazilian national holidays, computed locally (no network).

Fixed dates follow Lei 662/1949 (as amended), Lei 6.802/1980 (Aparecida) and
Lei 14.759/2023 (Consciência Negra, from 2024). Movable dates derive from
Easter. Carnaval, Ash Wednesday and Corpus Christi are federal *pontos
facultativos*, not holidays, so they are reported with ``kind="optional"``
and still count as business days. State and city holidays are out of scope.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Literal

from .errors import InvalidInputError
from .models import BusinessDay, Holiday

#: Lei 6.802/1980 completed today's list; earlier years would be wrong.
FIRST_YEAR = 1980
LAST_YEAR = 2199
_CONSCIENCIA_NEGRA_SINCE = 2024
_SATURDAY = 5

_FIXED: tuple[tuple[int, int, str], ...] = (
    (1, 1, "Confraternização Universal"),
    (4, 21, "Tiradentes"),
    (5, 1, "Dia do Trabalho"),
    (9, 7, "Independência do Brasil"),
    (10, 12, "Nossa Senhora Aparecida"),
    (11, 2, "Finados"),
    (11, 15, "Proclamação da República"),
    (12, 25, "Natal"),
)

# (offset from Easter Sunday in days, name, kind)
_MOVABLE: tuple[tuple[int, str, Literal["national", "optional"]], ...] = (
    (-48, "Carnaval", "optional"),
    (-47, "Carnaval", "optional"),
    (-46, "Quarta-feira de Cinzas", "optional"),
    (-2, "Sexta-feira Santa", "national"),
    (60, "Corpus Christi", "optional"),
)


def _check_year(year: int) -> None:
    if not FIRST_YEAR <= year <= LAST_YEAR:
        raise InvalidInputError(
            "invalid_year", f"Ano fora da faixa suportada ({FIRST_YEAR} a {LAST_YEAR})."
        )


def easter(year: int) -> date:
    """Easter Sunday in the Gregorian calendar (anonymous computus)."""
    golden = year % 19
    century, year_in_century = divmod(year, 100)
    leap_centuries, century_rest = divmod(century, 4)
    lunar_correction = (century + 8) // 25
    solar_correction = (century - lunar_correction + 1) // 3
    epact = (19 * golden + century - leap_centuries - solar_correction + 15) % 30
    quarter, quarter_rest = divmod(year_in_century, 4)
    weekday_shift = (32 + 2 * century_rest + 2 * quarter - epact - quarter_rest) % 7
    correction = (golden + 11 * epact + 22 * weekday_shift) // 451
    month, day = divmod(epact + weekday_shift - 7 * correction + 114, 31)
    return date(year, month, day + 1)


def national_holidays(year: int) -> list[Holiday]:
    """Every national holiday and federal ponto facultativo of ``year``, sorted by date."""
    _check_year(year)
    found = [Holiday(date=date(year, m, d), name=name, kind="national") for m, d, name in _FIXED]
    if year >= _CONSCIENCIA_NEGRA_SINCE:
        found.append(
            Holiday(
                date=date(year, 11, 20),
                name="Dia Nacional de Zumbi e da Consciência Negra",
                kind="national",
            )
        )
    sunday = easter(year)
    for offset, name, kind in _MOVABLE:
        found.append(Holiday(date=sunday + timedelta(days=offset), name=name, kind=kind))
    return sorted(found, key=lambda h: h.date)


def business_day(day: date) -> BusinessDay:
    """Whether ``day`` is a business day nationwide (weekends and national holidays are not)."""
    holiday = next((h for h in national_holidays(day.year) if h.date == day), None)
    weekend = day.weekday() >= _SATURDAY
    closed = weekend or (holiday is not None and holiday.kind == "national")
    return BusinessDay(date=day, is_business_day=not closed, weekend=weekend, holiday=holiday)
