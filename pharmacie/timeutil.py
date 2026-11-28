"""Fuseau Côte d'Ivoire et formats de dates lisibles."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

ABIDJAN = ZoneInfo("Africa/Abidjan")

_JOURS = (
    "lundi",
    "mardi",
    "mercredi",
    "jeudi",
    "vendredi",
    "samedi",
    "dimanche",
)
_MOIS = (
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)


def today_abidjan() -> date:
    return datetime.now(ABIDJAN).date()


def _parse_date(value: date | datetime | str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if "T" in text:
        return datetime.fromisoformat(text).date()
    return date.fromisoformat(text[:10])


def _parse_datetime(value: datetime | str) -> datetime:
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).strip())


def format_date_fr(value: date | datetime | str | None) -> str:
    """Ex. « jeudi 3 décembre 2026 »."""
    if value is None or value == "":
        return "—"
    d = _parse_date(value)
    return f"{_JOURS[d.weekday()]} {d.day} {_MOIS[d.month - 1]} {d.year}"


def format_datetime_fr(value: datetime | str | None) -> str:
    """Ex. « jeudi 3 décembre 2026 à 8 h 05 »."""
    if value is None or value == "":
        return "—"
    dt = _parse_datetime(value)
    return f"{format_date_fr(dt)} à {dt.hour} h {dt.minute:02d}"


def format_evenement_par(value: date | datetime | str | None, name: str | None) -> str:
    """Ex. « le jeudi 03 Décembre par Koné »."""
    if value is None or value == "":
        return "—"
    d = _parse_date(value)
    mois = _MOIS[d.month - 1]
    mois = mois[:1].upper() + mois[1:]
    who = (name or "").strip() or "—"
    return f"le {_JOURS[d.weekday()]} {d.day:02d} {mois} par {who}"
