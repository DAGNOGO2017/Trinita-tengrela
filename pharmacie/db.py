"""Accès SQLite — un fichier = source de vérité locale."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    theme TEXT NOT NULL DEFAULT 'clair' CHECK (theme IN ('clair', 'sombre')),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS user_roles (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('vendeur', 'gestionnaire')),
    PRIMARY KEY (user_id, role)
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    dosage TEXT,
    form TEXT,
    sale_price_fcfa INTEGER NOT NULL CHECK (sale_price_fcfa >= 0),
    unit TEXT NOT NULL,
    min_stock INTEGER,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (name, dosage, form)
);

CREATE TABLE IF NOT EXISTS lots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id),
    lot_number TEXT NOT NULL,
    expiry_date TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    purchase_price_pack_fcfa INTEGER,
    units_per_pack INTEGER,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (product_id, lot_number)
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS units (
    name TEXT PRIMARY KEY COLLATE NOCASE
);

CREATE TABLE IF NOT EXISTS suppliers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS receptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
    received_at TEXT NOT NULL,
    created_by INTEGER REFERENCES users(id),
    cancelled_at TEXT
);

CREATE TABLE IF NOT EXISTS reception_lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reception_id INTEGER NOT NULL REFERENCES receptions(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id),
    lot_id INTEGER NOT NULL REFERENCES lots(id),
    lot_number TEXT NOT NULL,
    expiry_date TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    purchase_price_pack_fcfa INTEGER,
    units_per_pack INTEGER
);

CREATE TABLE IF NOT EXISTS cash_days (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    opened_at TEXT NOT NULL,
    opened_by INTEGER NOT NULL REFERENCES users(id),
    opening_float_fcfa INTEGER NOT NULL CHECK (opening_float_fcfa >= 0),
    closed_at TEXT,
    closed_by INTEGER REFERENCES users(id),
    closing_count_fcfa INTEGER,
    closing_expected_fcfa INTEGER,
    closing_variance_fcfa INTEGER
);

CREATE TABLE IF NOT EXISTS cash_movements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cash_day_id INTEGER NOT NULL REFERENCES cash_days(id),
    kind TEXT NOT NULL CHECK (kind IN ('apport', 'depot_banque', 'depense')),
    amount_fcfa INTEGER NOT NULL CHECK (amount_fcfa > 0),
    motif TEXT NOT NULL,
    created_at TEXT NOT NULL,
    created_by INTEGER NOT NULL REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cash_day_id INTEGER NOT NULL REFERENCES cash_days(id),
    sold_at TEXT NOT NULL,
    seller_id INTEGER NOT NULL REFERENCES users(id),
    seller_username TEXT NOT NULL,
    client_name TEXT,
    total_fcfa INTEGER NOT NULL CHECK (total_fcfa >= 0),
    status TEXT NOT NULL CHECK (status IN ('validated', 'cancelled')),
    cancelled_at TEXT,
    cancelled_by INTEGER REFERENCES users(id),
    momo_ref TEXT
);

CREATE TABLE IF NOT EXISTS sale_lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id INTEGER NOT NULL REFERENCES sales(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id),
    product_name TEXT NOT NULL,
    dosage TEXT,
    form TEXT,
    unit TEXT NOT NULL,
    unit_price_fcfa INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    line_total_fcfa INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS sale_lot_allocations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_line_id INTEGER NOT NULL REFERENCES sale_lines(id) ON DELETE CASCADE,
    lot_id INTEGER NOT NULL REFERENCES lots(id),
    lot_number TEXT NOT NULL,
    expiry_date TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);

CREATE TABLE IF NOT EXISTS sale_payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id INTEGER NOT NULL REFERENCES sales(id) ON DELETE CASCADE,
    method TEXT NOT NULL CHECK (
        method IN ('especes', 'orange_money', 'mtn_momo', 'moov_money', 'wave')
    ),
    amount_fcfa INTEGER NOT NULL CHECK (amount_fcfa > 0)
);

CREATE TABLE IF NOT EXISTS manager_notices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL CHECK (kind IN ('caisse_ouverte', 'caisse_fermee')),
    actor_user_id INTEGER NOT NULL REFERENCES users(id),
    actor_username TEXT NOT NULL,
    cash_day_id INTEGER REFERENCES cash_days(id),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS manager_notice_reads (
    notice_id INTEGER NOT NULL REFERENCES manager_notices(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    read_at TEXT NOT NULL,
    PRIMARY KEY (notice_id, user_id)
);

CREATE TABLE IF NOT EXISTS stock_adjustments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_id INTEGER NOT NULL REFERENCES lots(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    motif TEXT NOT NULL CHECK (
        motif IN (
            'perte', 'casse', 'peremption',
            'correction_inventaire', 'retour_fournisseur'
        )
    ),
    quantity_before INTEGER NOT NULL,
    quantity_counted INTEGER NOT NULL CHECK (quantity_counted >= 0),
    delta INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    created_by INTEGER NOT NULL REFERENCES users(id),
    note TEXT
);
"""


def connect(db_path: Path | str) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _migrate_users_theme(conn: sqlite3.Connection) -> None:
    cols = {row[1] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
    if "theme" not in cols:
        conn.execute(
            "ALTER TABLE users ADD COLUMN theme TEXT NOT NULL DEFAULT 'clair'"
        )


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    _migrate_users_theme(conn)
    conn.execute(
        "INSERT OR IGNORE INTO settings (key, value) VALUES ('expiry_alert_days', '90')"
    )
    from pharmacie.catalog import ensure_default_units

    ensure_default_units(conn)
    conn.commit()
