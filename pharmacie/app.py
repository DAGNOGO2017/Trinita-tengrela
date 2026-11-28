"""Application Flask — hôte pharmacie (réseau local)."""

from __future__ import annotations

import os
import secrets
from datetime import date
from pathlib import Path

from flask import (
    Flask,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    send_from_directory,
    session,
    url_for,
)

from pharmacie.access import (
    current_roles,
    gestionnaire_required,
    inject_shell_context,
    login_required,
)
from pharmacie.adjustments import (
    MOTIF_LABELS,
    AdjustmentError,
    adjust_lot_by_count,
    get_clinic_address,
    get_clinic_phone,
    get_expiry_alert_days,
    list_adjustments,
    list_lots_for_adjustment,
    list_stock_alerts,
    set_clinic_contact,
    set_expiry_alert_days,
)
from pharmacie.auth import (
    AuthError,
    authenticate,
    create_user,
    ensure_bootstrap_admin,
    list_users,
    reset_password,
    set_user_active,
    set_user_theme,
    user_has_role,
)
from pharmacie.backup import ensure_daily_backup, export_backup, list_backups
from pharmacie.catalog import (
    CatalogError,
    add_opening_lot,
    create_product,
    deactivate_product,
    get_product,
    list_lots,
    list_products,
    paginate_products,
    list_units,
    product_label,
    reactivate_product,
    update_product,
)
from pharmacie.caisse import (
    CaisseError,
    cash_point,
    close_cash_day,
    day_report,
    find_cash_day_for_date,
    get_open_cash_day,
    list_cash_day_dates,
    list_cash_movements,
    open_cash_day,
    record_cash_movement,
)
from pharmacie.db import connect, init_schema
from pharmacie.receptions import (
    ReceptionError,
    cancel_reception,
    create_reception,
    create_supplier,
    deactivate_supplier,
    list_receptions,
    list_suppliers,
)
from pharmacie.sales import (
    PAYMENT_LABELS,
    SaleError,
    cancel_sale,
    format_fefo_preview,
    get_sale,
    list_sales_for_day,
    list_sales_history,
    preview_fefo,
    validate_sale,
    vendeur_peut_annuler,
)
from consultations import register_consultations
from pharmacie.paths import bundle_root, install_root
from pharmacie.seed import seed_dev_data

ROOT = install_root()
BUNDLE = bundle_root()
DEFAULT_DB = ROOT / "data" / "pharmacie.sqlite"
DEFAULT_BACKUPS = ROOT / "data" / "backups"
MAQUETTE_DIR = BUNDLE / "docs" / "maquette"
_PKG = Path(__file__).resolve().parent
_TEMPLATE_DIR = _PKG / "templates"
_STATIC_DIR = _PKG / "static"
if not _TEMPLATE_DIR.is_dir():
    _TEMPLATE_DIR = BUNDLE / "pharmacie" / "templates"
if not _STATIC_DIR.is_dir():
    _STATIC_DIR = BUNDLE / "pharmacie" / "static"


def create_app(
    *,
    db_path: Path | str | None = None,
    backup_dir: Path | str | None = None,
    seed_dev: bool | None = None,
    secret_key: str | None = None,
    readonly: bool | None = None,
) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(_TEMPLATE_DIR),
        static_folder=str(_STATIC_DIR),
    )
    app.config["DB_PATH"] = Path(db_path or os.environ.get("TRINITA_DB", DEFAULT_DB))
    app.config["BACKUP_DIR"] = Path(
        backup_dir or os.environ.get("TRINITA_BACKUP_DIR", DEFAULT_BACKUPS)
    )
    app.config["READONLY"] = (
        readonly
        if readonly is not None
        else os.environ.get("TRINITA_READONLY", "0") == "1"
    )
    # Production : pas de seed (défaut 0). Dev local : TRINITA_SEED_DEV=1 ou run.py --seed.
    # Jamais de seed en lecture seule (copie distante).
    app.config["SEED_DEV"] = (
        False
        if app.config["READONLY"]
        else (
            seed_dev
            if seed_dev is not None
            else os.environ.get("TRINITA_SEED_DEV", "0") == "1"
        )
    )
    app.secret_key = secret_key or os.environ.get("TRINITA_SECRET") or secrets.token_hex(32)

    @app.template_filter("fcfa")
    def fcfa_filter(value):
        if value is None:
            return "—"
        return f"{int(value)} FCFA"

    from pharmacie.timeutil import format_date_fr, format_datetime_fr, format_evenement_par

    @app.template_filter("date_fr")
    def date_fr_filter(value):
        return format_date_fr(value)

    @app.template_filter("datetime_fr")
    def datetime_fr_filter(value):
        return format_datetime_fr(value)

    @app.template_filter("evenement_par")
    def evenement_par_filter(value, name):
        return format_evenement_par(value, name)

    @app.context_processor
    def shell_context():
        theme = session.get("theme") or "clair"
        ctx: dict = {"readonly": app.config["READONLY"], "theme": theme}
        if "user_id" not in session:
            return ctx
        ctx.update(inject_shell_context())
        if ctx.get("is_gestionnaire") and getattr(g, "db", None) is not None:
            from pharmacie.notices import list_unread_notices

            ctx["manager_notices"] = list_unread_notices(
                g.db, int(session["user_id"])
            )
        else:
            ctx["manager_notices"] = []
        day = get_open_cash_day(g.db) if getattr(g, "db", None) is not None else None
        ctx["cash_day"] = day
        if day:
            ctx["cash_point"] = cash_point(g.db, day["id"])
        return ctx

    _READONLY_ALLOWED_ENDPOINTS = frozenset(
        {
            "login",
            "logout",
            "static",
            "maquette",
            "relay_upload",
            "set_theme",
            "marquer_notice_lue",
        }
    )

    @app.before_request
    def block_writes_if_readonly():
        if not app.config["READONLY"]:
            return None
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return None
        # Réception de copie sur le relais (POST machine-à-machine).
        if request.path.startswith("/relais/"):
            return None
        endpoint = request.endpoint or ""
        if endpoint in _READONLY_ALLOWED_ENDPOINTS or endpoint.startswith("static"):
            return None
        msg = "Consultation en lecture seule — modification impossible."
        if (
            request.path.startswith("/api/")
            or request.is_json
            or request.content_type == "application/octet-stream"
        ):
            return jsonify({"ok": False, "error": msg}), 403
        flash(msg, "erreur")
        return redirect(request.referrer or url_for("index"))

    @app.before_request
    def open_db() -> None:
        g.db = connect(app.config["DB_PATH"])

    @app.teardown_request
    def close_db(_exc: BaseException | None) -> None:
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.route("/")
    @login_required
    def index():
        g.nav_active = "accueil"
        alerts = list_stock_alerts(g.db)
        return render_template("accueil.html", alerts=alerts)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            username = request.form.get("username", "")
            password = request.form.get("password", "")
            user = authenticate(g.db, username, password)
            if user is None:
                flash("Identifiant ou mot de passe incorrect.", "erreur")
                return render_template("login.html"), 401
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["roles"] = user["roles"]
            session["theme"] = user.get("theme") or "clair"
            return redirect(url_for("index"))
        return render_template("login.html")

    @app.route("/logout", methods=["POST"])
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.route("/theme", methods=["POST"])
    @login_required
    def set_theme():
        try:
            theme = request.form.get("theme", "")
            set_user_theme(
                g.db,
                user_id=int(session["user_id"]),
                theme=theme,
            )
            session["theme"] = theme
        except (AuthError, ValueError) as exc:
            flash(str(exc), "erreur")
        return redirect(request.referrer or url_for("index"))

    @app.route("/notifications/<int:notice_id>/lu", methods=["POST"])
    @gestionnaire_required
    def marquer_notice_lue(notice_id: int):
        from pharmacie.notices import mark_notice_read

        mark_notice_read(
            g.db,
            notice_id=notice_id,
            user_id=int(session["user_id"]),
        )
        return redirect(request.referrer or url_for("index"))

    @app.route("/api/produits/recherche")
    @login_required
    def api_produits_recherche():
        """Suggestions live : dès le 1er caractère (nom / dosage / forme)."""
        q = request.args.get("q", "").strip()
        if not q:
            return jsonify({"results": []})
        active_only = request.args.get("actifs", "0") == "1"
        # Vente : actifs seulement si demandé ; catalogue peut tout voir.
        limit = min(int(request.args.get("limit", "40")), 100)
        products = list_products(g.db, active_only=active_only, query=q)[:limit]
        return jsonify(
            {
                "results": [
                    {
                        "id": p["id"],
                        "name": p["name"],
                        "label": p["label"],
                        "unit": p["unit"],
                        "sale_price_fcfa": p["sale_price_fcfa"],
                        "stock_total": p["stock_total"],
                        "stock_sellable": p["stock_sellable"],
                        "min_stock": p["min_stock"],
                        "is_active": bool(p["is_active"]),
                        "url": url_for("catalogue_fiche", product_id=p["id"])
                        if user_has_role({"roles": current_roles()}, "gestionnaire")
                        else None,
                    }
                    for p in products
                ]
            }
        )

    @app.route("/catalogue")
    @gestionnaire_required
    def catalogue():
        g.nav_active = "catalogue"
        q = request.args.get("q", "").strip() or None
        active_only = request.args.get("actifs") == "1"
        try:
            page = int(request.args.get("page", "1"))
        except ValueError:
            page = 1
        all_products = list_products(g.db, active_only=active_only, query=q)
        pagination = paginate_products(all_products, page=page)
        return render_template(
            "catalogue.html",
            products=pagination["items"],
            pagination=pagination,
            q=q or "",
            active_only=active_only,
        )

    @app.route("/catalogue/nouveau", methods=["GET", "POST"])
    @gestionnaire_required
    def catalogue_nouveau():
        g.nav_active = "catalogue"
        units = list_units(g.db)
        if request.method == "POST":
            try:
                min_raw = request.form.get("min_stock", "").strip()
                min_stock = int(min_raw) if min_raw != "" else None
                pid = create_product(
                    g.db,
                    name=request.form.get("name", ""),
                    dosage=request.form.get("dosage", ""),
                    form=request.form.get("form", ""),
                    sale_price_fcfa=int(request.form.get("sale_price_fcfa", "")),
                    unit=request.form.get("unit", ""),
                    min_stock=min_stock,
                )
                flash("Produit créé.", "ok")
                return redirect(url_for("catalogue_fiche", product_id=pid))
            except (CatalogError, ValueError) as exc:
                flash(str(exc), "erreur")
        return render_template("catalogue_form.html", units=units, product=None)

    @app.route("/catalogue/<int:product_id>")
    @gestionnaire_required
    def catalogue_fiche(product_id: int):
        g.nav_active = "catalogue"
        try:
            product = get_product(g.db, product_id)
        except CatalogError:
            flash("Produit introuvable.", "erreur")
            return redirect(url_for("catalogue"))
        lots = list_lots(g.db, product_id)
        products = list_products(g.db)
        row = next((p for p in products if p["id"] == product_id), None)
        return render_template(
            "catalogue_fiche.html",
            product=product,
            label=product_label(product),
            lots=lots,
            stock_total=row["stock_total"] if row else 0,
            stock_sellable=row["stock_sellable"] if row else 0,
            units=list_units(g.db),
        )

    @app.route("/catalogue/<int:product_id>/modifier", methods=["POST"])
    @gestionnaire_required
    def catalogue_modifier(product_id: int):
        try:
            min_raw = request.form.get("min_stock", "").strip()
            min_stock = int(min_raw) if min_raw != "" else None
            update_product(
                g.db,
                product_id,
                sale_price_fcfa=int(request.form.get("sale_price_fcfa", "")),
                unit=request.form.get("unit", ""),
                min_stock=min_stock,
            )
            flash("Fiche mise à jour.", "ok")
        except (CatalogError, ValueError) as exc:
            flash(str(exc), "erreur")
        return redirect(url_for("catalogue_fiche", product_id=product_id))

    @app.route("/catalogue/<int:product_id>/retirer", methods=["POST"])
    @gestionnaire_required
    def catalogue_retirer(product_id: int):
        try:
            deactivate_product(g.db, product_id)
            flash("Produit retiré du comptoir.", "ok")
        except CatalogError as exc:
            flash(str(exc), "erreur")
        return redirect(url_for("catalogue_fiche", product_id=product_id))

    @app.route("/catalogue/<int:product_id>/reactiver", methods=["POST"])
    @gestionnaire_required
    def catalogue_reactiver(product_id: int):
        try:
            reactivate_product(g.db, product_id)
            flash("Produit de nouveau actif.", "ok")
        except CatalogError as exc:
            flash(str(exc), "erreur")
        return redirect(url_for("catalogue_fiche", product_id=product_id))

    @app.route("/catalogue/<int:product_id>/lots", methods=["POST"])
    @gestionnaire_required
    def catalogue_ajouter_lot(product_id: int):
        try:
            purchase_raw = request.form.get("purchase_price_pack_fcfa", "").strip()
            units_raw = request.form.get("units_per_pack", "").strip()
            add_opening_lot(
                g.db,
                product_id=product_id,
                lot_number=request.form.get("lot_number", ""),
                expiry_date=date.fromisoformat(request.form.get("expiry_date", "")),
                quantity=int(request.form.get("quantity", "")),
                purchase_price_pack_fcfa=int(purchase_raw) if purchase_raw else None,
                units_per_pack=int(units_raw) if units_raw else None,
            )
            flash("Lot d'inventaire enregistré.", "ok")
        except (CatalogError, ValueError) as exc:
            flash(str(exc), "erreur")
        return redirect(url_for("catalogue_fiche", product_id=product_id))

    @app.route("/receptions")
    @gestionnaire_required
    def receptions():
        g.nav_active = "receptions"
        return render_template(
            "receptions.html",
            receptions=list_receptions(g.db),
            suppliers=list_suppliers(g.db, active_only=True),
            products=list_products(g.db, active_only=True),
        )

    @app.route("/receptions/nouvelle", methods=["POST"])
    @gestionnaire_required
    def receptions_nouvelle():
        try:
            product_ids = request.form.getlist("product_id")
            lot_numbers = request.form.getlist("lot_number")
            expiry_dates = request.form.getlist("expiry_date")
            quantities = request.form.getlist("quantity")
            prices = request.form.getlist("purchase_price_pack_fcfa")
            units_list = request.form.getlist("units_per_pack")
            if not product_ids:
                raise ReceptionError("Au moins une ligne de réception est requise")
            lines = []
            for i, product_id in enumerate(product_ids):
                price_raw = (prices[i] if i < len(prices) else "").strip()
                units_raw = (units_list[i] if i < len(units_list) else "").strip()
                lines.append(
                    {
                        "product_id": int(product_id),
                        "lot_number": lot_numbers[i] if i < len(lot_numbers) else "",
                        "expiry_date": date.fromisoformat(
                            expiry_dates[i] if i < len(expiry_dates) else ""
                        ),
                        "quantity": int(quantities[i] if i < len(quantities) else ""),
                        "purchase_price_pack_fcfa": int(price_raw) if price_raw else None,
                        "units_per_pack": int(units_raw) if units_raw else None,
                    }
                )
            create_reception(
                g.db,
                supplier_id=int(request.form.get("supplier_id", "")),
                created_by=session.get("user_id"),
                lines=lines,
            )
            flash("Réception enregistrée.", "ok")
        except (ReceptionError, ValueError, CatalogError) as exc:
            flash(str(exc), "erreur")
        return redirect(url_for("receptions"))

    @app.route("/receptions/<int:reception_id>/annuler", methods=["POST"])
    @gestionnaire_required
    def receptions_annuler(reception_id: int):
        try:
            cancel_reception(g.db, reception_id)
            flash("Réception annulée, stock rétabli.", "ok")
        except ReceptionError as exc:
            flash(str(exc), "erreur")
        return redirect(url_for("receptions"))

    @app.route("/fournisseurs", methods=["GET", "POST"])
    @gestionnaire_required
    def fournisseurs():
        g.nav_active = "fournisseurs"
        if request.method == "POST":
            try:
                create_supplier(
                    g.db,
                    name=request.form.get("name", ""),
                    phone=request.form.get("phone") or None,
                )
                flash("Fournisseur ajouté.", "ok")
                return redirect(url_for("fournisseurs"))
            except ReceptionError as exc:
                flash(str(exc), "erreur")
        return render_template(
            "fournisseurs.html",
            suppliers=list_suppliers(g.db, active_only=False),
        )

    @app.route("/fournisseurs/<int:supplier_id>/retirer", methods=["POST"])
    @gestionnaire_required
    def fournisseurs_retirer(supplier_id: int):
        try:
            deactivate_supplier(g.db, supplier_id)
            flash("Fournisseur retiré des prochaines réceptions.", "ok")
        except ReceptionError as exc:
            flash(str(exc), "erreur")
        return redirect(url_for("fournisseurs"))

    @app.route("/vente")
    @login_required
    def vente():
        g.nav_active = "vente"
        return render_template("vente.html")

    @app.route("/api/vente/preview", methods=["POST"])
    @login_required
    def api_vente_preview():
        data = request.get_json(silent=True) or {}
        lines = data.get("lines") or []
        try:
            preview = preview_fefo(g.db, lines)
            for item in preview:
                item["fefo_label"] = format_fefo_preview(item["allocations"])
            return jsonify({"ok": True, "lines": preview, "total": sum(i["line_total_fcfa"] for i in preview)})
        except (SaleError, CatalogError, ValueError) as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400

    @app.route("/vente/valider", methods=["POST"])
    @login_required
    def vente_valider():
        data = request.get_json(silent=True) or {}
        try:
            payments = {
                "especes": int(data.get("especes") or 0),
                "orange_money": int(data.get("orange_money") or 0),
                "mtn_momo": int(data.get("mtn_momo") or 0),
                "moov_money": int(data.get("moov_money") or 0),
                "wave": int(data.get("wave") or 0),
            }
            sale_id = validate_sale(
                g.db,
                seller_id=int(session["user_id"]),
                seller_username=session.get("username") or "",
                lines=data.get("lines") or [],
                payments=payments,
                client_name=data.get("client_name"),
                momo_ref=data.get("momo_ref"),
            )
            return jsonify({"ok": True, "sale_id": sale_id, "receipt_url": url_for("vente_recu", sale_id=sale_id)})
        except (SaleError, CatalogError, ValueError) as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400

    @app.route("/vente/<int:sale_id>/recu")
    @login_required
    def vente_recu(sale_id: int):
        g.nav_active = "vente"
        try:
            sale = get_sale(g.db, sale_id)
        except SaleError:
            flash("Vente introuvable.", "erreur")
            return redirect(url_for("vente"))
        return render_template(
            "recu.html",
            sale=sale,
            payment_labels=PAYMENT_LABELS,
            clinic_phone=get_clinic_phone(g.db) or None,
            clinic_address=get_clinic_address(g.db) or None,
        )

    @app.route("/tickets")
    @login_required
    def tickets():
        g.nav_active = "tickets"
        is_gest = user_has_role({"roles": current_roles()}, "gestionnaire")
        day = get_open_cash_day(g.db)
        if is_gest:
            sales = list_sales_history(g.db)
            scope = "historique"
        else:
            sales = list_sales_for_day(g.db, day["id"]) if day else []
            scope = "jour"
        for s in sales:
            s["can_cancel"] = bool(
                s.get("status") == "validated"
                and (is_gest or vendeur_peut_annuler(s))
            )
        return render_template(
            "tickets.html",
            sales=sales,
            cash_day=day,
            tickets_scope=scope,
        )

    @app.route("/tickets/<int:sale_id>/annuler", methods=["POST"])
    @login_required
    def tickets_annuler(sale_id: int):
        try:
            cancel_sale(
                g.db,
                sale_id,
                cancelled_by=int(session["user_id"]),
                is_gestionnaire=user_has_role(
                    {"roles": current_roles()}, "gestionnaire"
                ),
            )
            flash("Ticket annulé. Stock et caisse mis à jour.", "ok")
        except SaleError as exc:
            flash(str(exc), "erreur")
        return redirect(url_for("tickets"))

    @app.route("/ajustements", methods=["GET", "POST"])
    @gestionnaire_required
    def ajustements():
        g.nav_active = "ajustements"
        if request.method == "POST":
            try:
                adjust_lot_by_count(
                    g.db,
                    lot_id=int(request.form.get("lot_id", "")),
                    counted_quantity=int(request.form.get("counted_quantity", "")),
                    motif=request.form.get("motif", ""),
                    created_by=int(session["user_id"]),
                    note=request.form.get("note"),
                )
                flash("Ajustement enregistré.", "ok")
            except (AdjustmentError, ValueError) as exc:
                flash(str(exc), "erreur")
            return redirect(url_for("ajustements"))
        return render_template(
            "ajustements.html",
            lots=list_lots_for_adjustment(g.db),
            history=list_adjustments(g.db),
            motifs=MOTIF_LABELS,
        )

    @app.route("/comptes", methods=["GET", "POST"])
    @gestionnaire_required
    def comptes():
        g.nav_active = "comptes"
        if request.method == "POST":
            action = request.form.get("action")
            try:
                if action == "creer":
                    roles = request.form.getlist("roles")
                    create_user(
                        g.db,
                        username=request.form.get("username", ""),
                        password=request.form.get("password", ""),
                        roles=roles,
                    )
                    flash("Compte créé.", "ok")
                elif action == "reset":
                    reset_password(
                        g.db,
                        user_id=int(request.form.get("user_id", "")),
                        new_password=request.form.get("new_password", ""),
                    )
                    flash("Mot de passe réinitialisé.", "ok")
                elif action == "activer":
                    set_user_active(
                        g.db,
                        user_id=int(request.form.get("user_id", "")),
                        active=True,
                    )
                    flash("Compte réactivé.", "ok")
                elif action == "desactiver":
                    uid = int(request.form.get("user_id", ""))
                    if uid == int(session["user_id"]):
                        raise AuthError("Vous ne pouvez pas désactiver votre propre compte")
                    set_user_active(g.db, user_id=uid, active=False)
                    flash("Compte désactivé.", "ok")
                else:
                    flash("Action inconnue.", "erreur")
            except (AuthError, ValueError) as exc:
                flash(str(exc), "erreur")
            return redirect(url_for("comptes"))
        return render_template("comptes.html", users=list_users(g.db))

    @app.route("/parametres", methods=["GET", "POST"])
    @gestionnaire_required
    def parametres():
        g.nav_active = "parametres"
        if request.method == "POST":
            action = request.form.get("action", "seuil")
            try:
                if action == "seuil":
                    set_expiry_alert_days(
                        g.db, int(request.form.get("expiry_alert_days", ""))
                    )
                    flash("Paramètres enregistrés.", "ok")
                elif action == "coordonnees":
                    set_clinic_contact(
                        g.db,
                        phone=request.form.get("clinic_phone", ""),
                        address=request.form.get("clinic_address", ""),
                    )
                    flash("Coordonnées du reçu enregistrées.", "ok")
                elif action == "backup_now":
                    path = ensure_daily_backup(
                        app.config["DB_PATH"], app.config["BACKUP_DIR"]
                    )
                    flash(f"Copie à jour : {path.name}", "ok")
                elif action == "relay_push":
                    from pharmacie.relay_client import RelayConfig, push_sqlite_to_relay

                    cfg = RelayConfig.from_env()
                    if not cfg.enabled:
                        flash(
                            "Relais non configuré (TRINITA_RELAY_URL + TRINITA_RELAY_TOKEN).",
                            "erreur",
                        )
                    else:
                        result = push_sqlite_to_relay(app.config["DB_PATH"], cfg)
                        if result.ok:
                            flash("Copie envoyée au relais.", "ok")
                        else:
                            flash(
                                f"Envoi relais échoué (la vente locale continue) : {result.error}",
                                "erreur",
                            )
                else:
                    flash("Action inconnue.", "erreur")
            except (AdjustmentError, ValueError) as exc:
                flash(str(exc), "erreur")
            return redirect(url_for("parametres"))
        if not app.config["READONLY"]:
            ensure_daily_backup(app.config["DB_PATH"], app.config["BACKUP_DIR"])
        from pharmacie.relay_client import RelayConfig

        return render_template(
            "parametres.html",
            expiry_alert_days=get_expiry_alert_days(g.db),
            clinic_phone=get_clinic_phone(g.db),
            clinic_address=get_clinic_address(g.db),
            backups=list_backups(app.config["BACKUP_DIR"]),
            relay_enabled=RelayConfig.from_env().enabled,
        )

    @app.route("/parametres/sauvegarde/exporter")
    @gestionnaire_required
    def parametres_export_backup():
        """Télécharge une copie SQLite (à enregistrer sur clé USB)."""
        from datetime import datetime

        from pharmacie.timeutil import ABIDJAN

        stamp = datetime.now(ABIDJAN).strftime("%Y%m%d-%H%M%S")
        export_name = f"pharmacie-export-{stamp}.sqlite"
        tmp = app.config["BACKUP_DIR"] / "exports" / export_name
        export_backup(app.config["DB_PATH"], tmp)
        return send_file(
            tmp,
            as_attachment=True,
            download_name=export_name,
            mimetype="application/octet-stream",
        )

    @app.route("/rapports")
    @gestionnaire_required
    def rapports():
        """Rapports de journées — gestionnaire seulement, consultation par date."""
        g.nav_active = "rapports"
        dates = list_cash_day_dates(g.db)
        raw = (request.args.get("date") or "").strip()
        selected: date | None = None
        if raw:
            try:
                selected = date.fromisoformat(raw)
            except ValueError:
                flash("Date invalide.", "erreur")
                selected = None
        if selected is None and dates:
            selected = date.fromisoformat(dates[0])
        elif selected is None:
            from pharmacie.timeutil import today_abidjan

            selected = today_abidjan()

        day_row = find_cash_day_for_date(g.db, selected)
        report = day_report(g.db, day_row["id"]) if day_row else None
        return render_template(
            "rapports.html",
            report=report,
            selected_date=selected.isoformat(),
            available_dates=dates,
            payment_labels=PAYMENT_LABELS,
        )

    @app.route("/caisse", methods=["GET", "POST"])
    @login_required
    def caisse():
        g.nav_active = "caisse"
        day = get_open_cash_day(g.db)
        point = cash_point(g.db, day["id"]) if day else None
        movements = list_cash_movements(g.db, day["id"]) if day else []
        if request.method == "POST":
            action = request.form.get("action")
            try:
                if action == "ouvrir":
                    open_cash_day(
                        g.db,
                        opened_by=int(session["user_id"]),
                        opening_float_fcfa=int(request.form.get("opening_float_fcfa", "")),
                    )
                    flash("Journée de caisse ouverte.", "ok")
                elif action == "cloturer":
                    if day is None:
                        raise CaisseError("Aucune journée ouverte")
                    close_cash_day(
                        g.db,
                        day_id=day["id"],
                        closed_by=int(session["user_id"]),
                        counted_cash_fcfa=int(request.form.get("counted_cash_fcfa", "")),
                    )
                    flash("Journée clôturée.", "ok")
                elif action == "mouvement":
                    if not user_has_role(
                        {"roles": current_roles()}, "gestionnaire"
                    ):
                        flash("Réservé au gestionnaire.", "erreur")
                    elif day is None:
                        raise CaisseError("Aucune journée ouverte")
                    else:
                        record_cash_movement(
                            g.db,
                            cash_day_id=day["id"],
                            kind=request.form.get("kind", ""),
                            amount_fcfa=int(request.form.get("amount_fcfa", "")),
                            motif=request.form.get("motif", ""),
                            created_by=int(session["user_id"]),
                        )
                        flash("Mouvement d’espèces enregistré.", "ok")
                else:
                    flash("Action inconnue.", "erreur")
            except (CaisseError, ValueError) as exc:
                flash(str(exc), "erreur")
            return redirect(url_for("caisse"))
        return render_template(
            "caisse.html",
            cash_day=day,
            point=point,
            movements=movements,
        )

    @app.route("/maquette/")
    @app.route("/maquette/<path:filename>")
    def maquette(filename: str = "index.html"):
        """Aperçu UI statique (docs/maquette) — hors logique métier."""
        return send_from_directory(MAQUETTE_DIR, filename)

    register_consultations(app)

    with app.app_context():
        conn = connect(app.config["DB_PATH"])
        init_schema(conn)
        if app.config["SEED_DEV"]:
            seed_dev_data(conn)
        else:
            ensure_bootstrap_admin(conn)
        conn.close()
        if not app.config["READONLY"]:
            # Copie journalière locale — indépendante du relais distant.
            try:
                ensure_daily_backup(app.config["DB_PATH"], app.config["BACKUP_DIR"])
            except Exception:
                # Ne bloque jamais le démarrage du comptoir.
                pass
            # Envoi relais : immédiat (thread) + périodique — jamais bloquant.
            try:
                import threading

                from pharmacie.relay_client import (
                    RelayConfig,
                    push_sqlite_to_relay,
                    start_periodic_relay_push,
                )

                db_path = app.config["DB_PATH"]
                cfg = RelayConfig.from_env()

                def _push() -> None:
                    try:
                        push_sqlite_to_relay(db_path, cfg)
                    except Exception:
                        pass

                if cfg.enabled:
                    threading.Thread(target=_push, daemon=True).start()
                    start_periodic_relay_push(db_path, cfg)
            except Exception:
                pass

    return app
