# Besoin — Module consultations (en préparation)

Document vivant. Les règles métier définitives seront figées ici **avant** le TDD métier (pas d’invention dans le code).

## Contexte

- Même dépôt `Trinita-tengrela`, même hôte, même fichier SQLite.
- Module **à côté** de `pharmacie/` (pas un second programme).
- La pharmacie reste autonome : une consultation / ordonnance pourra plus tard alimenter un ticket ; **l’absence de ce lien ne bloque pas la vente**.

## Principes déjà figés (hérités)

1. Fonctionnement **local** sur l’hôte ; pas de dépendance Internet pour enregistrer une consultation.
2. UI et docs en **français**.
3. Comptes nominatifs existants ; d’éventuels rôles spécifiques (ex. médecin) seront ajoutés seulement s’ils sont validés.

## Périmètre cible (à préciser)

- Accueil / file d’attente des patients du jour ?
- Compte-rendu de consultation (texte libre / champs structurés) ?
- Ordonnance → envoi vers la pharmacie (ticket pré-rempli) ?
- Tarification consultation (FCFA) et encaissement (caisse pharmacie partagée ou caisse séparée) ?
- Dossier patient (identité, historique) — partiel ou reporté ?

## Hors périmètre pour le premier incrément consultations

- Téléconsultation, imagerie, labo, assurance / tiers-payant détaillé — sauf décision contraire écrite ici.

## Questions ouvertes (bloquent le TDD métier)

1. Qui saisit la consultation (médecin seul, ou aussi gestionnaire / infirmier) ?
2. Faut-il un **dossier patient** dès le premier incrément, ou seulement un nom + motif du jour ?
3. L’ordonnance doit-elle créer un **panier pharmacie** immédiatement, ou seulement un document imprimable au début ?
4. La consultation est-elle **payée** (montant FCFA) et, si oui, via quelle caisse ?

Tant que ces points ne sont pas tranchés : le module expose un écran « en préparation » uniquement.
