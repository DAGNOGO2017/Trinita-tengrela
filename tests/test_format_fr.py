"""Dates affichées en français lisible (rapports, etc.)."""

from datetime import date, datetime

from pharmacie.timeutil import format_date_fr, format_datetime_fr, format_evenement_par


def test_format_date_fr_jour_mois_annee() -> None:
    # 28 novembre 2026 = samedi
    assert format_date_fr(date(2026, 11, 28)) == "samedi 28 novembre 2026"
    # 3 décembre 2026 = jeudi
    assert format_date_fr(date(2026, 12, 3)) == "jeudi 3 décembre 2026"
    assert format_date_fr("2026-12-03") == "jeudi 3 décembre 2026"


def test_format_datetime_fr_avec_heure() -> None:
    assert (
        format_datetime_fr("2026-12-03T08:05:00+00:00")
        == "jeudi 3 décembre 2026 à 8 h 05"
    )
    assert (
        format_datetime_fr(datetime(2026, 12, 3, 14, 30, 0))
        == "jeudi 3 décembre 2026 à 14 h 30"
    )


def test_format_evenement_par_nom() -> None:
    # 3 décembre 2026 = jeudi
    assert (
        format_evenement_par("2026-12-03T08:05:00+00:00", "Koné")
        == "le jeudi 03 Décembre par Koné"
    )
    assert format_evenement_par(None, "Koné") == "—"


def test_format_datetime_fr_vide() -> None:
    assert format_datetime_fr(None) == "—"
    assert format_datetime_fr("") == "—"
