"""Contrôle d'accès HTTP."""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable, TypeVar

from flask import flash, g, redirect, session, url_for

from pharmacie.auth import user_has_role

F = TypeVar("F", bound=Callable[..., Any])


def login_required(view: F) -> F:
    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped  # type: ignore[return-value]


def gestionnaire_required(view: F) -> F:
    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any):
        if "user_id" not in session:
            return redirect(url_for("login"))
        roles = session.get("roles", [])
        if not user_has_role({"roles": roles}, "gestionnaire"):
            flash("Réservé au gestionnaire.", "erreur")
            return redirect(url_for("index"))
        return view(*args, **kwargs)

    return wrapped  # type: ignore[return-value]


def current_roles() -> list[str]:
    return list(session.get("roles", []))


def inject_shell_context() -> dict[str, Any]:
    roles = current_roles()
    return {
        "username": session.get("username"),
        "roles": roles,
        "is_gestionnaire": user_has_role({"roles": roles}, "gestionnaire"),
        "is_vendeur": user_has_role({"roles": roles}, "vendeur"),
        "nav_active": getattr(g, "nav_active", None),
    }
