"""Mode lecture seule (copie distante) — docs/besoin.md."""

from pharmacie.app import create_app


def test_lecture_seule_refuse_mutations(tmp_path) -> None:
    app = create_app(
        db_path=tmp_path / "ro.sqlite",
        seed_dev=False,
        secret_key="test",
        readonly=True,
    )
    client = app.test_client()
    client.post("/login", data={"username": "admin", "password": "admin123"})

    resp = client.post(
        "/caisse",
        data={"action": "ouvrir", "opening_float_fcfa": "1000"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"lecture" in resp.data.lower()

    vente = client.post(
        "/vente/valider",
        json={
            "lines": [{"product_id": 1, "quantity": 1}],
            "especes": 100,
            "orange_money": 0,
            "mtn_momo": 0,
            "moov_money": 0,
            "wave": 0,
        },
    )
    assert vente.status_code == 403
    data = vente.get_json()
    assert data["ok"] is False
    assert "lecture" in data["error"].lower()


def test_lecture_seule_autorise_consultation(tmp_path) -> None:
    app = create_app(
        db_path=tmp_path / "ro2.sqlite",
        seed_dev=False,
        secret_key="test",
        readonly=True,
    )
    client = app.test_client()
    client.post("/login", data={"username": "admin", "password": "admin123"})
    assert client.get("/").status_code == 200
    assert client.get("/catalogue").status_code == 200
    assert client.get("/tickets").status_code == 200
    page = client.get("/")
    assert b"lecture" in page.data.lower()


def test_ecriture_normale_sans_readonly(tmp_path) -> None:
    app = create_app(
        db_path=tmp_path / "rw.sqlite",
        seed_dev=False,
        secret_key="test",
        readonly=False,
    )
    client = app.test_client()
    client.post("/login", data={"username": "admin", "password": "admin123"})
    resp = client.post(
        "/caisse",
        data={"action": "ouvrir", "opening_float_fcfa": "500"},
        follow_redirects=True,
    )
    assert "ouverte".encode("utf-8") in resp.data
