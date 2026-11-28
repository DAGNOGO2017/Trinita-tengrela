# Workflow de développement — Trinita-tengrela

Ce fichier est **obligatoire** pour tout travail dans le dépôt. La règle Cursor du projet y renvoie.

## Principes

1. **La spec prime** : `docs/besoin.md` (fonctionnel), `docs/technique.md`, `docs/architecture.md`.
2. **TDD sur le métier** : test qui échoue → code minimal → refactor ; pas de règle métier sans test écrit avant.
3. **Ne pas inventer** : en cas de doute fonctionnel ou technique non tranché, **poser la question à l’utilisateur** et attendre la validation. Ne pas supposer une réponse.
4. **Installations** : toute installation d’outil sur le Mac doit **déclencher la demande d’approbation** système / Cursor ; l’utilisateur valide.
5. **Git** : commits seulement sur demande explicite ; **push uniquement par l’utilisateur** (sauf demande contraire explicite).
6. **Revue indépendante** : après chaque ajout métier, un agent séparé vérifie la conformité à la spec avant de continuer.

## Boucle pour chaque ajout

```mermaid
flowchart TD
  A["Lire docs/besoin.md\n(+ technique / architecture)"] --> B{"Point flou ?"}
  B -->|Oui| C["Poser la question\nattendre validation"]
  C --> A
  B -->|Non| D["Écrire le test\nqui échoue"]
  D --> E["Écrire le code minimal"]
  E --> F["Tests verts"]
  F --> G{"Spec / docs\nà jour ?"}
  G -->|Non| H["Mettre à jour les docs"]
  H --> I["Revue agent indépendant"]
  G -->|Oui| I
  I --> J{"Conforme ?"}
  J -->|Non| K["Corriger"]
  K --> F
  J -->|Oui| L["Ajout suivant\nou stop"]
```

## TDD — périmètre

- **Obligatoire** : stock, lots/FEFO, ventes, annulations, caisse, droits, alertes, règles de refus.
- **UI HTML/CSS** : peut suivre juste après le métier vert ; pas de test pixel-perfect obligatoire. Les règles métier exposées par l’UI restent couvertes côté tests métier / intégration légère si pertinent.

## Revue par agent indépendant

Après chaque incrément (ex. « validation de vente », « réception », « clôture de caisse ») :

1. L’agent développeur **lance un agent séparé** (nouveau contexte).
2. Cet agent reçoit : les chemins `docs/besoin.md` (sections concernées), éventuellement `docs/architecture.md`, le **diff** et/ou les tests ajoutés — **pas** le récit détaillé des choix d’implémentation du développeur.
3. Il répond **conforme** ou **non conforme** (écarts listés par rapport à la spec).
4. Si non conforme : correction → tests → **nouvelle revue** avant l’incrément suivant.

La revue ne remplace pas les tests ; elle vérifie l’alignement **spec ↔ comportement**.

## Données de test

- Un **seed de produits / lots de test** est maintenu pour développer et démontrer.
- La production démarre avec un catalogue vide (hors compte admin initial).

## Contrôle du Mac

- Autorisé pour **lancer l’application**, vérifier le comportement, et installer un outil **après approbation** utilisateur.
- Ne pas explorer ni modifier des dossiers hors projet sans demande.

## Ordre de construction (pharmacie)

1. Cadre (docs + règles) — **fait**.
2. Squelette Python hôte + auth minimale — **fait**.
3. Catalogue / lots / inventaire — **fait**.
4. Réceptions — **fait**.
5. Ventes + FEFO + reçu — **fait**.
6. Caisse (ouverture, point, clôture, écarts, mouvements hors ventes) — **fait**.
7. Ajustements + alertes — **fait**.
8. Sauvegardes locales — **fait**.
8bis. Comptes, coordonnées reçu, historique tickets gestionnaire — **fait**.
9. Relais + consultation distante (**phase 2**) — lecture seule + envoi optionnel (sans coupler le cœur à sa disponibilité).
10. Thème clair/sombre par utilisateur — **fait**.
11. Paquet Windows / démarrage auto clinique — **scripts + `INSTALLATION.txt` + doc** ; CI `.github/workflows/windows-build.yml`.
12. Module **consultations** — squelette + `docs/besoin-consultations.md` ; TDD métier après réponses aux questions ouvertes.

## Definition of done d’un incrément

- [ ] Tests métier écrits avant / avec TDD et verts
- [ ] Comportement aligné avec `docs/besoin.md`
- [ ] Docs mises à jour si la règle a changé
- [ ] Revue agent indépendant **conforme**
- [ ] Aucune dépendance nouvelle du cœur métier envers le relais
