"""Données de développement (produits / lots de test)."""

from __future__ import annotations

import sqlite3

from pharmacie.auth import ensure_bootstrap_admin
from pharmacie.receptions import create_supplier, list_suppliers

# Fiches détaillées (lots réalistes) + catalogue élargi pour tester la recherche.
_CORE_PRODUCTS = [
    {
        "name": "Paracétamol",
        "dosage": "500 mg",
        "form": "comprimé",
        "sale_price_fcfa": 100,
        "unit": "comprimé",
        "min_stock": 50,
        "lots": [
            {
                "lot_number": "PARA-A1",
                "expiry_date": "2027-06-30",
                "quantity": 200,
                "purchase_price_pack_fcfa": 1500,
                "units_per_pack": 20,
            },
            {
                "lot_number": "PARA-B2",
                "expiry_date": "2026-12-15",
                "quantity": 80,
                "purchase_price_pack_fcfa": 1500,
                "units_per_pack": 20,
            },
        ],
    },
    {
        "name": "Amoxicilline",
        "dosage": "500 mg",
        "form": "gélule",
        "sale_price_fcfa": 250,
        "unit": "gélule",
        "min_stock": 30,
        "lots": [
            {
                "lot_number": "AMOX-01",
                "expiry_date": "2027-01-31",
                "quantity": 120,
                "purchase_price_pack_fcfa": 4000,
                "units_per_pack": 16,
            },
        ],
    },
    {
        "name": "Gants d'examen",
        "dosage": None,
        "form": "taille M",
        "sale_price_fcfa": 50,
        "unit": "pièce",
        "min_stock": 100,
        "lots": [
            {
                "lot_number": "GANT-M-09",
                "expiry_date": "2028-03-01",
                "quantity": 500,
                "purchase_price_pack_fcfa": 3500,
                "units_per_pack": 100,
            },
        ],
    },
    {
        "name": "Sérum physiologique",
        "dosage": "500 ml",
        "form": "flacon",
        "sale_price_fcfa": 750,
        "unit": "flacon",
        "min_stock": 10,
        "lots": [
            {
                "lot_number": "SP-500-03",
                "expiry_date": "2026-04-30",
                "quantity": 25,
                "purchase_price_pack_fcfa": 5000,
                "units_per_pack": 10,
            },
        ],
    },
]

# Catalogue élargi (~100 fiches) pour la recherche.
_CATALOG_ROWS: list[tuple[str, str | None, str | None, int, str, int | None]] = [
    ("Ibuprofène", "400 mg", "comprimé", 150, "comprimé", 40),
    ("Ibuprofène", "200 mg", "comprimé", 100, "comprimé", 40),
    ("Aspirine", "500 mg", "comprimé", 120, "comprimé", 30),
    ("Métronidazole", "250 mg", "comprimé", 200, "comprimé", 25),
    ("Métronidazole", "500 mg", "comprimé", 300, "comprimé", 25),
    ("Ciprofloxacine", "500 mg", "comprimé", 450, "comprimé", 20),
    ("Azithromycine", "250 mg", "comprimé", 500, "comprimé", 15),
    ("Azithromycine", "500 mg", "comprimé", 800, "comprimé", 15),
    ("Doxycycline", "100 mg", "gélule", 350, "gélule", 20),
    ("Cotrimoxazole", "480 mg", "comprimé", 200, "comprimé", 30),
    ("Érythromycine", "250 mg", "comprimé", 280, "comprimé", 20),
    ("Céfalexine", "500 mg", "gélule", 400, "gélule", 20),
    ("Fluconazole", "150 mg", "gélule", 600, "gélule", 10),
    ("Albendazole", "400 mg", "comprimé", 350, "comprimé", 20),
    ("Mebendazole", "100 mg", "comprimé", 250, "comprimé", 20),
    ("Artémether-Luméfantrine", "20/120 mg", "comprimé", 1500, "comprimé", 15),
    ("Quinine", "300 mg", "comprimé", 200, "comprimé", 20),
    ("Chloroquine", "100 mg", "comprimé", 150, "comprimé", 20),
    ("Oméprazole", "20 mg", "gélule", 300, "gélule", 25),
    ("Ranitidine", "150 mg", "comprimé", 200, "comprimé", 20),
    ("Métoclopramide", "10 mg", "comprimé", 150, "comprimé", 20),
    ("Dompéridone", "10 mg", "comprimé", 180, "comprimé", 20),
    ("Lopéramide", "2 mg", "gélule", 200, "gélule", 15),
    ("Sulfate ferreux", "200 mg", "comprimé", 100, "comprimé", 40),
    ("Acide folique", "5 mg", "comprimé", 80, "comprimé", 40),
    ("Vitamine C", "500 mg", "comprimé", 150, "comprimé", 30),
    ("Vitamine B complexe", None, "comprimé", 200, "comprimé", 30),
    ("Calcium", "500 mg", "comprimé", 180, "comprimé", 25),
    ("Zinc", "20 mg", "comprimé", 150, "comprimé", 25),
    ("Multivitamines", None, "comprimé", 250, "comprimé", 30),
    ("Salbutamol", "4 mg", "comprimé", 200, "comprimé", 20),
    ("Salbutamol", "100 µg", "inhalateur", 3500, "pièce", 5),
    ("Prednisolone", "5 mg", "comprimé", 150, "comprimé", 25),
    ("Prednisolone", "20 mg", "comprimé", 300, "comprimé", 15),
    ("Dexaméthasone", "0,5 mg", "comprimé", 120, "comprimé", 20),
    ("Hydrocortisone", "1%", "crème", 1200, "tube", 10),
    ("Diclofénac", "50 mg", "comprimé", 200, "comprimé", 30),
    ("Diclofénac", "1%", "gel", 1500, "tube", 10),
    ("Tramadol", "50 mg", "gélule", 400, "gélule", 10),
    ("Codéine + Paracétamol", "30/500 mg", "comprimé", 350, "comprimé", 15),
    ("Amlodipine", "5 mg", "comprimé", 250, "comprimé", 20),
    ("Amlodipine", "10 mg", "comprimé", 350, "comprimé", 20),
    ("Énalapril", "5 mg", "comprimé", 200, "comprimé", 20),
    ("Énalapril", "10 mg", "comprimé", 300, "comprimé", 20),
    ("Losartan", "50 mg", "comprimé", 400, "comprimé", 15),
    ("Atenolol", "50 mg", "comprimé", 250, "comprimé", 20),
    ("Furosémide", "40 mg", "comprimé", 150, "comprimé", 25),
    ("Hydrochlorothiazide", "25 mg", "comprimé", 120, "comprimé", 25),
    ("Metformine", "500 mg", "comprimé", 150, "comprimé", 40),
    ("Metformine", "850 mg", "comprimé", 200, "comprimé", 40),
    ("Glibenclamide", "5 mg", "comprimé", 180, "comprimé", 25),
    ("Insuline NPH", "100 UI/ml", "flacon", 8500, "flacon", 5),
    ("Insuline rapide", "100 UI/ml", "flacon", 9000, "flacon", 5),
    ("Sérum glucosé", "5% 500 ml", "flacon", 800, "flacon", 15),
    ("Sérum glucosé", "10% 500 ml", "flacon", 900, "flacon", 10),
    ("Ringer lactate", "500 ml", "flacon", 1000, "flacon", 15),
    ("Eau pour préparation injectable", "10 ml", "ampoule", 100, "ampoule", 50),
    ("Sérum physiologique", "10 ml", "ampoule", 150, "ampoule", 40),
    ("Povidone iodée", "10%", "flacon", 1500, "flacon", 10),
    ("Alcool modifié", "70% 125 ml", "flacon", 800, "flacon", 15),
    ("Eau oxygénée", "10 volumes", "flacon", 600, "flacon", 15),
    ("Chlorhexidine", "0,05%", "flacon", 1200, "flacon", 10),
    ("Betadine scrub", "4%", "flacon", 2500, "flacon", 8),
    ("Compresses stériles", "10x10 cm", "boîte", 2000, "boîte", 10),
    ("Sparadrap", None, "rouleau", 500, "pièce", 20),
    ("Bande de crêpe", "10 cm", "rouleau", 700, "pièce", 15),
    ("Seringue", "5 ml", None, 100, "pièce", 50),
    ("Seringue", "10 ml", None, 120, "pièce", 50),
    ("Aiguille", "21G", None, 50, "pièce", 100),
    ("Aiguille", "23G", None, 50, "pièce", 100),
    ("Cathéter IV", "20G", None, 400, "pièce", 20),
    ("Cathéter IV", "22G", None, 400, "pièce", 20),
    ("Gants d'examen", None, "taille S", 50, "pièce", 100),
    ("Gants d'examen", None, "taille L", 50, "pièce", 100),
    ("Masque chirurgical", None, None, 75, "pièce", 100),
    ("Tabliers jetables", None, None, 200, "pièce", 30),
    ("Thermomètre digital", None, None, 3500, "pièce", 5),
    ("Tensiomètre bras", None, None, 15000, "pièce", 2),
    ("Glucomètre bandelettes", None, "boîte 50", 8000, "boîte", 5),
    ("ORL gouttes", None, "flacon", 1200, "flacon", 10),
    ("Collyre antibiotique", None, "flacon", 1800, "flacon", 10),
    ("Pommade oculaire", None, "tube", 1500, "tube", 10),
    ("Miconazole", "2%", "crème", 1400, "tube", 10),
    ("Clotrimazole", "1%", "crème", 1300, "tube", 10),
    ("Benzyl benzoate", "25%", "lotion", 1000, "flacon", 10),
    ("Perméthrine", "5%", "crème", 2500, "tube", 8),
    ("ORS (SRO)", None, "sachet", 100, "sachet", 50),
    ("Charbon activé", "250 mg", "comprimé", 150, "comprimé", 20),
    ("Smectite", "3 g", "sachet", 300, "sachet", 25),
    ("Phloroglucinol", "80 mg", "comprimé", 250, "comprimé", 20),
    ("Buscopan", "10 mg", "comprimé", 300, "comprimé", 15),
    ("Cetirizine", "10 mg", "comprimé", 200, "comprimé", 25),
    ("Loratadine", "10 mg", "comprimé", 250, "comprimé", 25),
    ("Prométhazine", "25 mg", "comprimé", 180, "comprimé", 20),
    ("Diazépam", "5 mg", "comprimé", 200, "comprimé", 10),
    ("Phénobarbital", "100 mg", "comprimé", 150, "comprimé", 15),
    ("Carbamazépine", "200 mg", "comprimé", 300, "comprimé", 15),
    ("Valproate de sodium", "500 mg", "comprimé", 450, "comprimé", 10),
    ("Amoxicilline + Acide clavulanique", "1 g", "comprimé", 700, "comprimé", 15),
    ("Ceftriaxone", "1 g", "flacon", 2500, "flacon", 10),
    ("Gentamicine", "80 mg", "ampoule", 800, "ampoule", 15),
    ("Métronidazole", "500 mg", "perfusion", 1200, "flacon", 10),
    ("Paracétamol", "1000 mg", "comprimé", 150, "comprimé", 40),
    ("Paracétamol", "125 mg", "sachet", 100, "sachet", 30),
    ("Paracétamol", "2,4%", "sirop", 1200, "flacon", 15),
    ("Ibuprofène", "100 mg/5 ml", "sirop", 1500, "flacon", 10),
    ("Amoxicilline", "250 mg/5 ml", "sirop", 1800, "flacon", 10),
    ("Nystatine", None, "suspension", 1600, "flacon", 10),
    ("Érythromycine", None, "pommade", 1100, "tube", 10),
    ("Vaseline", None, "pot", 800, "pièce", 15),
    ("Cotons hydrophiles", None, "paquet", 600, "pièce", 20),
    ("Lingettes désinfectantes", None, "boîte", 2500, "boîte", 8),
]


def _lot_for(index: int, name: str) -> dict:
    year = 2027 + (index % 3)
    month = (index % 12) + 1
    day = 10 + (index % 18)
    slug = "".join(ch for ch in name.upper() if ch.isalnum())[:6] or "PROD"
    return {
        "lot_number": f"{slug}-{index:03d}",
        "expiry_date": f"{year}-{month:02d}-{day:02d}",
        "quantity": 20 + (index * 3) % 180,
        "purchase_price_pack_fcfa": 1000 + (index * 37) % 5000,
        "units_per_pack": 10 + (index % 20),
    }


def build_dev_products() -> list[dict]:
    products: list[dict] = [dict(p) for p in _CORE_PRODUCTS]
    start = len(products)
    for i, row in enumerate(_CATALOG_ROWS):
        name, dosage, form, price, unit, min_stock = row
        products.append(
            {
                "name": name,
                "dosage": dosage,
                "form": form,
                "sale_price_fcfa": price,
                "unit": unit,
                "min_stock": min_stock,
                "lots": [_lot_for(start + i, name)],
            }
        )
    return products


DEV_PRODUCTS = build_dev_products()


def seed_dev_data(conn: sqlite3.Connection) -> None:
    """Idempotent : admin bootstrap + ~100 produits/lots de test."""
    ensure_bootstrap_admin(conn)

    if not list_suppliers(conn, active_only=False):
        create_supplier(conn, name="COPHARMED", phone="07 00 00 00 01")
        create_supplier(conn, name="UBIPHARM", phone="07 00 00 00 02")

    for product in DEV_PRODUCTS:
        existing = conn.execute(
            """
            SELECT id FROM products
            WHERE name = ?
              AND IFNULL(dosage, '') = IFNULL(?, '')
              AND IFNULL(form, '') = IFNULL(?, '')
            """,
            (product["name"], product["dosage"], product["form"]),
        ).fetchone()
        if existing:
            product_id = existing["id"]
        else:
            cur = conn.execute(
                """
                INSERT INTO products (
                    name, dosage, form, sale_price_fcfa, unit, min_stock
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    product["name"],
                    product["dosage"],
                    product["form"],
                    product["sale_price_fcfa"],
                    product["unit"],
                    product["min_stock"],
                ),
            )
            product_id = int(cur.lastrowid)

        for lot in product["lots"]:
            conn.execute(
                """
                INSERT OR IGNORE INTO lots (
                    product_id, lot_number, expiry_date, quantity,
                    purchase_price_pack_fcfa, units_per_pack
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    product_id,
                    lot["lot_number"],
                    lot["expiry_date"],
                    lot["quantity"],
                    lot["purchase_price_pack_fcfa"],
                    lot["units_per_pack"],
                ),
            )

    conn.commit()
