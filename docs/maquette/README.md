# Maquette UI — Pharmacie Trinita

Prototype HTML statique dérivé de `docs/besoin.md` et du design system `design-system/trinita-tengrela/`.

## Ouvrir

Via l’hôte Flask (recommandé) :

1. Lancer `.venv/bin/python run.py --dev`
2. Se connecter (`admin` / `admin123`)
3. Accueil → **Ouvrir la maquette UI**, ou directement `http://127.0.0.1:8080/maquette/`

Fichier seul (sans serveur) :

```bash
open docs/maquette/index.html
```

## Écrans

| Écran | Contenu aligné sur la spec |
| --- | --- |
| Connexion | Comptes nominatifs |
| Accueil | Alertes périmés / 90 j / réassort |
| Vente | Recherche, ticket, lots FEFO, paiement multi-moyens |
| Tickets | Jour, reçu, annulation entière |
| Caisse | Point, répartition, écart à la clôture |
| Catalogue | Fiches, prix FCFA, actifs / retirés |
| Réceptions | Une ligne = un lot |
| Ajustements | Quantité comptée → écart |
| Fournisseurs | Carnet nom / téléphone |
| Paramètres | Seuil péremption, reçu, sauvegarde USB |

Bascule **Vendeur / Gestionnaire** dans la barre supérieure pour masquer les écrans réservés au gestionnaire.

## Intégration dépôt

| Élément | Emplacement |
| --- | --- |
| HTML maquette | `docs/maquette/index.html` |
| CSS maquette | `docs/maquette/maquette.css` |
| Route Flask | `/maquette/` (`pharmacie/app.py`) |
| Design system | `design-system/trinita-tengrela/` |
| UI réelle | `pharmacie/templates/` + `pharmacie/static/style.css` + `ui.js` |

La maquette n’écrit **pas** dans SQLite : aperçu de cible UI seulement.
