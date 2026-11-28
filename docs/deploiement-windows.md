# Déploiement Windows — hôte pharmacie Trinita

Document vivant. Objectif : **double-clic** pour démarrer l’hôte, sans installer Python à la clinique.

Une copie courte destinée au PC hôte est aussi fournie dans le paquet : `INSTALLATION.txt`.

## Rôles (rappel)

| Machine | Rôle |
| --- | --- |
| **PC hôte** | Exécute `TrinitaHote.exe` + SQLite ; démarre avec Windows si configuré ; peut aussi encaisser |
| **Postes vendeurs** | Navigateur seulement → `http://<ip-hote>:8080` |
| **Relais VPS** | Optionnel ; voir `docs/technique.md` |

---

## Installation rapide — PC hôte

1. **Copier** le dossier `TrinitaHote` sur le PC (ex. `C:\Trinita\`).
2. **Double-cliquer** `demarrer-hote.bat`  
   - lance `TrinitaHote.exe` (Python embarqué)  
   - ouvre le navigateur sur http://127.0.0.1:8080  
   - alternative : double-clic direct sur `TrinitaHote.exe` (sans ouverture auto du navigateur)
3. **Première connexion** : compte admin créé au premier démarrage → **changer le mot de passe**, créer les vendeurs (menu Comptes).
4. **Démarrage avec Windows** (recommandé) : clic droit sur `installer-demarrage-auto.ps1` → *Exécuter avec PowerShell*.
5. **Pare-feu** : autoriser le port **8080** en entrée (réseau privé).
6. Noter l’**IP LAN** de l’hôte pour les caisses.

### Chaque jour

- Avec démarrage auto : allumer le PC hôte, puis utiliser le navigateur.
- Sans démarrage auto : double-clic `demarrer-hote.bat`.

### Retirer le démarrage auto

Exécuter `desinstaller-demarrage-auto.ps1` (PowerShell).

---

## Postes vendeurs (autres PC)

1. Même réseau que l’hôte.
2. Navigateur → `http://<IP-hote>:8080`
3. Compte **vendeur** (créé par le gestionnaire).

Aucun Python, aucun paquet Trinita sur ces postes.

---

## Contenu du dossier livré (`TrinitaHote`)

| Fichier | Rôle |
| --- | --- |
| `TrinitaHote.exe` | Exécutable de l’hôte (double-clic) |
| `demarrer-hote.bat` | Double-clic recommandé : exe + navigateur |
| `installer-demarrage-auto.ps1` | Lance l’hôte à l’ouverture de session Windows |
| `desinstaller-demarrage-auto.ps1` | Retire ce démarrage auto |
| `INSTALLATION.txt` | Ce mode d’emploi (lisible sur le PC hôte) |

Sources dans le dépôt : `packaging/windows/`.

---

## Construire le paquet (PC Windows de build)

1. Cloner / copier le dépôt.
2. Depuis la racine :

```powershell
powershell -ExecutionPolicy Bypass -File packaging\windows\build-pyinstaller.ps1
```

3. Livrer le dossier `packaging\out\TrinitaHote\` (exe + scripts + `INSTALLATION.txt`).

### Validation automatique (CI)

Workflow `.github/workflows/windows-build.yml` : build sur `windows-latest`, artefact `TrinitaHote-windows`.  
Prérequis : dépôt sur GitHub avec Actions activées.

---

## Mode développement (sans exe)

Sur un PC avec le dépôt + venv :

```bat
packaging\windows\demarrer-hote.bat
```

Utilise `.venv\Scripts\python.exe run.py` s’il n’y a pas encore d’exe.

---

## Configuration optionnelle

Fichier `.env` **à côté de l’exe** (ou variables système) — voir `.env.example` :

- `TRINITA_DB`, `TRINITA_BACKUP_DIR`, `TRINITA_SECRET`, `TRINITA_PORT`
- Relais : `TRINITA_RELAY_URL`, `TRINITA_RELAY_TOKEN`

**Ne jamais** activer `TRINITA_SEED_DEV=1` en production.

---

## Checklist avant mise en service

- [ ] Double-clic `demarrer-hote.bat` OK (vente + sauvegarde USB testées)
- [ ] Démarrage auto vérifié après redémarrage du PC
- [ ] Mot de passe admin changé ; comptes vendeurs créés
- [ ] Coordonnées reçu renseignées
- [ ] Pare-feu 8080 OK ; un poste vendeur joint `http://<ip>:8080`
- [ ] Relais : uniquement si un VPS est prêt
