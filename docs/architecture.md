# Architecture — Trinita-tengrela

Document vivant. Décrire le **mode de fonctionnement** réel ; mettre à jour dès qu’un schéma ou un flux change.

## Vue d’ensemble

Application modulaire pour la Clinique Trinita (Tengrela). Premier module : **pharmacie**. Les modules futurs cohabitent dans le même dépôt et la même installation hôte, avec des frontières de code claires.

## Schéma réseau (comptoir + copie distante)

```mermaid
flowchart LR
  subgraph clinique["Clinique — réseau local"]
    vendeurA["Poste vendeur A\nnavigateur"]
    vendeurB["Poste vendeur B\nnavigateur"]
    hote["PC hôte\nPython + Waitress + SQLite"]
    vendeurA -->|"HTTP :8080"| hote
    vendeurB -->|"HTTP :8080"| hote
  end
  relais["Relais VPS\nHTTPS + lecture seule"]
  gerant["PC gestionnaire\nnavigateur"]
  hote -.->|"POST /relais/upload\nBearer token"| relais
  gerant -->|"consultation UI\nlecture seule"| relais
```

**Règle** : les flèches en pointillés peuvent être absentes ; le sous-graphe « Clinique » doit continuer à fonctionner seul.

## Flux d’une vente

```mermaid
sequenceDiagram
  actor V as Vendeur
  participant N as Navigateur
  participant H as Hôte Flask
  participant DB as SQLite

  V->>N: Ouvre la caisse
  N->>H: Recherche produit / panier
  H->>DB: Lit catalogue et stock vendable
  H-->>N: Suggestions, lignes, lots FEFO proposés
  V->>N: Valide paiement
  N->>H: POST validation vente
  H->>DB: Transaction : stock + caisse + ticket
  alt Stock insuffisant ou journée fermée
    H-->>N: Refus
  else OK
    H-->>N: Reçu (écran / impression)
  end
```

## Modules applicatifs (cible)

```mermaid
flowchart TB
  app["Application Trinita-tengrela"]
  app --> auth["Comptes / sessions"]
  app --> pharmacie["Module pharmacie"]
  app --> consultations["Module consultations\n(squelette)"]
  pharmacie --> catalogue["Catalogue / lots"]
  pharmacie --> ventes["Ventes / reçus"]
  pharmacie --> caisse["Journée de caisse"]
  pharmacie --> stock["Réceptions / ajustements"]
```

Le module consultations s’enregistre via `register_consultations(app)` ; aucune table métier tant que `docs/besoin-consultations.md` n’est pas tranché.

## Données

- **Un fichier SQLite** sur l’hôte : comptes, catalogue, lots, mouvements, ventes, caisse, paramètres (seuil péremption, coordonnées reçus).
- Sauvegardes = copies de ce fichier.
- Relais = copie du même fichier, **lecture seule** côté gestionnaire distant.

## Décisions d’architecture figées (v1)

| Décision | Choix |
| --- | --- |
| Hébergement comptoir | PC hôte local, pas le cloud |
| UI | HTML serveur + JS léger |
| Concurrence stock | Contrôle à la validation côté hôte |
| FEFO | Calcul côté serveur à la validation (lots montrés avant) |
| Distant | Fichier complet, jamais requis pour vendre |

## Évolution

Quand un nouveau module arrive : l’ajouter sur ce schéma, préciser ses dépendances envers la pharmacie (ex. ordonnance → ticket), et mettre à jour `docs/besoin.md`.
