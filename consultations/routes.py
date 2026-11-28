"""Routes HTTP du module consultations (squelette)."""

from __future__ import annotations

from flask import Flask, g, render_template

from pharmacie.access import login_required


def register(app: Flask) -> None:
    @app.route("/consultations")
    @login_required
    def consultations_index():
        g.nav_active = "consultations"
        return render_template("consultations/index.html")
