"""Recherche interactive produits — dès le premier caractère."""

from pharmacie.app import create_app


def _client(tmp_path, seed=True):
    app = create_app(
        db_path=tmp_path / "search.sqlite",
        seed_dev=seed,
        secret_key="test",
    )
    client = app.test_client()
    client.post("/login", data={"username": "admin", "password": "admin123"})
    return client


def test_recherche_des_le_premier_caractere(tmp_path) -> None:
    client = _client(tmp_path)
    resp = client.get("/api/produits/recherche?q=p")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "results" in data
    assert len(data["results"]) >= 1
    assert all(
        "p" in r["label"].lower() or "p" in r["name"].lower() for r in data["results"]
    )


def test_recherche_affine_avec_plus_de_lettres(tmp_path) -> None:
    client = _client(tmp_path)
    large = client.get("/api/produits/recherche?q=a").get_json()["results"]
    narrow = client.get("/api/produits/recherche?q=amox").get_json()["results"]
    assert len(narrow) >= 1
    assert len(narrow) <= len(large)
    assert all("amox" in r["label"].lower() for r in narrow)


def test_recherche_vide_sans_query(tmp_path) -> None:
    client = _client(tmp_path)
    resp = client.get("/api/produits/recherche?q=")
    assert resp.status_code == 200
    assert resp.get_json()["results"] == []


def test_recherche_exige_connexion(tmp_path) -> None:
    app = create_app(
        db_path=tmp_path / "anon.sqlite",
        seed_dev=False,
        secret_key="test",
    )
    resp = app.test_client().get("/api/produits/recherche?q=para")
    assert resp.status_code in (302, 401)
