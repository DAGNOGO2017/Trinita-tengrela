# Spécification technique — Trinita-tengrela

Document vivant. Toute évolution d’architecture technique doit le mettre à jour avec le code.

## Stack retenue

| Couche | Choix |
| --- | --- |
| Langage | **Python 3.12+** |
| Serveur HTTP | **Flask** + **Waitress** (1 processus sur l’hôte Windows) |
| UI | **HTML / CSS** + **JavaScript léger** sur les écrans interactifs (caisse). Pas de React, pas d’Angular |
| Données | **SQLite** (un fichier sur l’hôte) |
| Auth | Mots de passe en **empreinte** (pas de clair en base ni dans git) |
| Fuseau | `Africa/Abidjan` |
| Monnaie | FCFA, **entiers** |
| Port local par défaut | **8080** (`http://<ip-hote>:8080`) |

## Pourquoi ce choix

- Postes Windows peu performants : les caisses n’installent **que le navigateur déjà présent**.
- Le développeur maîtrise surtout Python → maintenance possible.
- SQLite = fichier unique pour sauvegarde USB et copie distante.
- Le comptoir reste autonome hors ligne.

## Rôles des machines

### PC hôte (clinique)

- Exécute le programme (Python **embarqué** dans le paquet Windows ; l’équipe n’installe pas Python à la main).
- Conserve le fichier SQLite.
- Démarre avec Windows.
- Peut aussi ouvrir le navigateur pour encaisser.
- Installations visibles côté clinique : Windows, paquet Trinita, navigateur, pilote imprimante si besoin.

### Poste vendeur

- Même réseau local que l’hôte.
- Navigateur uniquement.
- Aucun Node/Python/Angular sur ce poste.

### Poste gestionnaire (distant)

- Même application en mode **lecture** sur la **dernière copie** du fichier reçue via le relais.
- Sans relais / sans Internet : pas de consultation distante ; **la vente locale continue**.

### Relais (VPS, phase 2)

- Petit serveur HTTPS qui reçoit le fichier SQLite (`run_relay.py`, port **8081** en dév).
- Auth machine : secret partagé `TRINITA_RELAY_TOKEN` (Bearer) pour `POST /relais/upload`.
- Consultation : **même application** en `TRINITA_READONLY=1` sur `latest.sqlite` ; login gestionnaire (comptes de la copie).
- Hôte clinique : `TRINITA_RELAY_URL` + `TRINITA_RELAY_TOKEN` ; envoi au démarrage, toutes les **15 min** (`TRINITA_RELAY_INTERVAL_SEC`) et bouton Paramètres. **Échec = vente intacte.**
- Budget indicatif : **environ 4 000 à 10 000 FCFA / mois** (ordre de grandeur 3,50–12 € selon hébergeur).
- **Non requis** pour le fonctionnement du comptoir.

## Structure du dépôt (cible)

```
Trinita-tengrela/
  docs/                 # besoin, technique, architecture, workflow
  docs/maquette/        # maquette UI HTML (aperçu /maquette/)
  design-system/        # tokens & MASTER design (ui-ux-pro-max)
  .cursor/rules/        # règles agent
  pharmacie/            # module pharmacie (premier module)
  consultations/        # module consultations (squelette)
  packaging/windows/    # scripts hôte Windows + build PyInstaller
  .github/workflows/    # CI build Windows
  tests/                # pytest (TDD métier)
  ...
```

- Maquette : `http://127.0.0.1:8080/maquette/` (fichier source `docs/maquette/index.html`).
- UI réelle : tokens / shell alignés sur la maquette (`pharmacie/static/style.css`). Catalogue gestionnaire : `/catalogue`.
- Lien depuis l’accueil une fois connecté.

D’autres modules (ex. consultations) s’ajouteront **à côté** de `pharmacie/`, pas dans un dépôt séparé.

## Développement sur MacBook

- Environnement : `venv` Python, Flask, Waitress, pytest (`python3 -m venv .venv` puis `pip install -r requirements.txt`).
- Tests : `.venv/bin/pytest`.
- Lancer l’hôte : `.venv/bin/python run.py` (Waitress, port **8080**) ou `.venv/bin/python run.py --dev`.
- Navigateur : `http://127.0.0.1:8080` — avec seed : compte `admin` / `admin123`.
- **Seed désactivé par défaut** (comportement production / catalogue vide + bootstrap admin).
- Activer le catalogue de test (~100 produits) : `.venv/bin/python run.py --seed` ou `TRINITA_SEED_DEV=1`.
- Variables utiles : voir `.env.example` (`TRINITA_DB`, `TRINITA_SEED_DEV`, `TRINITA_SECRET`, `TRINITA_BACKUP_DIR`, `TRINITA_READONLY`, `TRINITA_RELAY_URL`, `TRINITA_RELAY_TOKEN`, `TRINITA_RELAY_INTERVAL_SEC`, `TRINITA_RELAY_STORE`).
- Fichier SQLite dév par défaut : `data/pharmacie.sqlite` (ignoré par git).
- Relais local de test : `TRINITA_RELAY_TOKEN=dev .venv/bin/python run_relay.py` puis sur l’hôte `TRINITA_RELAY_URL=http://127.0.0.1:8081/relais/upload` + même token.
- Paquet Windows : `packaging/windows/` → `TrinitaHote.exe` (double-clic) + `demarrer-hote.bat` + démarrage auto ; mode d’emploi `INSTALLATION.txt` et guide `docs/deploiement-windows.md`.

## Données et sauvegarde

- Fichier SQLite = source de vérité locale (`data/pharmacie.sqlite` par défaut).
- Copie journalière automatique au démarrage de l’hôte : `data/backups/pharmacie-AAAA-MM-JJ.sqlite`.
- Export USB à la demande (gestionnaire) : **Paramètres → Exporter le fichier SQLite**.
- Variables : `TRINITA_BACKUP_DIR` pour changer le dossier des copies.
- Copie distante = **fichier complet** reçu par le relais (`data/relay/latest.sqlite`) ; son absence n’affecte pas la vente.

## Sécurité minimale (v1)

- Comptes nominatifs, session jusqu’à déconnexion.
- Pas de secret d’installation commité (mot de passe dév local hors git).
- Relais : HTTPS en production + Bearer token pour l’upload ; consultation via comptes gestionnaire de la copie.

## Git

- Dépôt git **local**.
- L’utilisateur **pousse lui-même** vers le remote quand il le décide.
- L’agent ne fait **pas** de `git push` sauf demande explicite.

## Installations sur le Mac de développement

- Toute installation d’outil (Homebrew, Python, paquets système, etc.) passe par une **demande d’approbation** affichée sur le Mac ; l’utilisateur valide.
- L’agent ne suppose pas qu’un outil est installé : il vérifie, puis demande.
