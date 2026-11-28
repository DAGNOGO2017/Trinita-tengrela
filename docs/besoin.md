# Besoin — Clinique Trinita (Tengrela)

Document vivant. Toute évolution du fonctionnement doit mettre à jour ce fichier dans le même travail que le code.

## Contexte

- **Établissement** : Clinique Trinita, Tengrela, Côte d’Ivoire.
- **Produit** : application web de gestion de la clinique, organisée en modules.
- **Périmètre actuel** : module **pharmacie** (stock et ventes) opérationnel.
- **Module suivant** : **consultations** — squelette en place ; règles métier dans `docs/besoin-consultations.md` (à trancher avant le TDD).
- **Objectif de la première version** : outil du quotidien au comptoir (ventes, réceptions, stock), avant les tableaux de marge / chiffre d’affaires détaillés.

## Principes non négociables

1. La **vente et le stock local ne dépendent jamais** d’Internet ni du serveur distant. Sans relais, le gestionnaire n’a pas la copie distante ; le comptoir continue.
2. Un seul dépôt de stock pharmacie (médicaments et consommables).
3. Interface et documentation fonctionnelle en **français**.

---

## Catalogue et stock

- Catalogue **vide en production** au premier démarrage ; le gestionnaire crée les fiches.
- En **développement / tests**, un jeu de **produits de test** (et lots) est fourni pour avancer rapidement.
- Une fiche = un produit précis (nom + dosage + forme quand ils existent). Ex. paracétamol 500 mg comprimé ≠ 1000 mg.
- Champs utiles : nom, dosage/forme si besoin, **prix de vente en FCFA entiers** (obligatoire pour vendre), unité de vente, seuil de réassort optionnel.
- Unités proposées : comprimé, gélule, plaquette, flacon, tube, ampoule, sachet, pièce, boîte ; le gestionnaire peut ajouter un libellé.
- Quantités toujours **entières**.
- Stock compté en **unité de vente**. À la réception d’un conditionnement, on indique combien d’unités de vente il contient.
- Produit sans prix → ne peut pas être mis sur un ticket.
- Produit retiré du comptoir : plus proposé à la vente ; historique conservé.
- Liste catalogue : **pagination de 10 produits par page** (filtres / recherche conservés).

### Lots et péremption

- Chaque réception / inventaire d’ouverture : quantité, **lot**, **date de péremption**, prix d’achat du conditionnement reçu quand connu.
- À la vente : attribution **FEFO** (plus proche péremption d’abord), y compris multi-lots.
- Lot périmé : **visible, invendable** ; retrait du rayon via ajustement « Péremption » par le gestionnaire.
- Seuil d’alerte péremption : **un seul nombre pour toute la pharmacie**, défaut **90 jours**, **modifiable** par le gestionnaire.
- Accueil : produits périmés, dans le délai d’alerte, et au seuil de réassort (seulement si un minimum est défini).

### Fournisseurs et réceptions

- Carnet fournisseurs (nom, téléphone) ; fournisseur retirable sans effacer l’historique.
- Réception = livraison d’un fournisseur ; **une ligne = un lot** ; une même livraison peut regrouper **plusieurs lignes / lots**.
- Prix d’achat saisi = celui de la facture pour le conditionnement reçu ; coût unitaire dérivé (affichage arrondi au franc).
- Réception annulable tant qu’aucune unité de ses lots n’a été vendue.

### Inventaire d’ouverture et ajustements

- Avant la première vente réelle : inventaire d’ouverture (quantité, lot, péremption, prix d’achat si connu).
- Ajustements (gestionnaire) : perte, casse, péremption, correction inventaire, retour fournisseur.
- Ajustement par lot : saisie de la **quantité comptée** ; le système calcule l’écart ; stock lot ≥ 0.

---

## Ventes

- Comptoir ouvert aux clients **sans consultation** ; une ordonnance pourra s’y brancher plus tard.
- Recherche produit **par le nom**, **interactive dès le premier caractère** (liste filtrée, sans second panneau sous le champ) ; à la vente, uniquement produits du catalogue actifs.
- Ticket multi-lignes ; même produit déjà présent → on augmente la quantité.
- Avant validation : affichage des **lots qui seront prélevés** ; le vendeur peut encore modifier.
- Stock insuffisant (vendable) → **vente refusée**.
- Concurrence : deux caisses ne peuvent pas prendre la dernière unité deux fois ; la seconde validation est refusée.
- Validation atomique : coupure avant validation → stock et caisse inchangés.
- Paiement **immédiat**, total couvert ; répartition possible (espèces, Orange Money, MTN MoMo, Moov Money, Wave). Numéro de transaction Mobile Money **facultatif**.
- Nom client **facultatif** (pas de téléphone pour l’instant).
- Ticket conserve nom / dosage / forme / prix **du moment de la vente**.
- Date = date/heure d’enregistrement (fuseau Côte d’Ivoire).
- Vente validée **non modifiable** : **annulation du ticket entier** (stock rendu aux lots, paiement retiré de la caisse). Le ticket **annulé reste visible** dans les listes / l’historique. Pour un seul produit : annuler puis ressaisir.
- Annulation par un **vendeur** : uniquement dans les **30 minutes** suivant l’enregistrement, et si la journée n’est **pas clôturée**. Au-delà de 30 minutes, ou après clôture : **gestionnaire** seulement (totaux du jour recalculés).

### Reçu

- Affiché à l’écran ; impression optionnelle via imprimante Windows déjà installée.
- Contenu : Clinique Trinita, Tengrela, téléphone/adresse si configurés, date, vendeur, client si saisi, lignes avec **lot et péremption**, total, moyens de paiement.
- Reçu **interne** (pharmacies dispensées FNE) ; facture normalisée pour d’autres activités = hors périmètre actuel.

---

## Caisse

- **Une seule caisse** pharmacie, partagée par tous les postes.
- Vente uniquement si une **journée est ouverte**.
- Ouverture : saisie du **fond de caisse** (peut différer du comptage de la veille).
- Clôture **manuelle** (même après minuit) ; pas de nouvelle ouverture sans clôture précédente.
- À chaque ouverture ou fermeture, les **gestionnaires** reçoivent une notification avec le nom de la personne (ex. *Koné a ouvert la caisse.*). Le vendeur ne la voit pas. Elle reste jusqu’à ce que le gestionnaire la marque lue.
- Point de caisse **à tout moment** : total ventes, par moyen, espèces attendues (fond + espèces encaissées − espèces d’annulation ± mouvements hors ventes).
- Comptage saisi à l’ouverture et à la clôture ; **écart enregistré**, clôture quand même.
- Mouvements d’espèces hors ventes (gestionnaire) : apport monnaie, dépôt banque, dépense — avec motif.
- Vendeur : tickets **du jour**. Gestionnaire : **tout l’historique**.
- **Rapports des journées** (gestionnaire seul) : pour une **date choisie**, synthèse des ventes (par moyen), tickets validés / annulés, fond, espèces attendues, mouvements hors ventes, et **déclaration de clôture** (comptage saisi + écart). On peut revenir sur n’importe quelle journée déjà ouverte. Ouverture et clôture se lisent *le jeudi 03 Décembre par Koné* (jour, date, « par » et nom de la personne).

---

## Personnes et droits

- Comptes nominatifs (mot de passe en empreinte).
- Rôles : **vendeur**, **gestionnaire** (cumulables).
- Installation : premier compte gestionnaire ; il crée les autres et peut réinitialiser un mot de passe.
- En développement local : compte initial `admin` / `admin123` (hors git, à changer avant la clinique).
- Session ouverte jusqu’à déconnexion ; nom sur le ticket = utilisateur connecté.
- Thème d’interface **clair** (défaut) ou **sombre**, mémorisé **par utilisateur**.
- Gestionnaire seul : produits, prix, réceptions, ajustements, fournisseurs, seuil péremption, comptes, sauvegarde fichier, mouvements espèces hors ventes, **rapports des journées**.
- À distance (copie) : **consultation seulement** (stock, lots, alertes, ventes, annulations, point de caisse, réceptions).

---

## Postes et réseau

- Postes sous **Windows** à la clinique ; ouverture dans le **navigateur**.
- **Hôte** : conserve SQLite + exécute le programme ; allumé pendant le service ; peut aussi encaisser.
- **Postes vendeurs** : même réseau local que l’hôte ; navigateur seul ; pas d’autre runtime à installer.
- Hôte éteint → les autres attendent.
- Copie journalière locale sur l’hôte + export fichier USB à la demande (gestionnaire).
- Relais Internet **optionnel** : envoi automatique du fichier SQLite dès qu’Internet est là ; gestionnaire lit la dernière copie. **Absence du relais = pas d’impact sur la vente.**

---

## Hors périmètre (reporté)

Crédit patient, ordonnancier réglementaire détaillé, stupéfiants, FNE pour autres activités, tableaux de chiffre/marge avancés (les prix d’achat sont déjà conservés pour plus tard). Consultations : voir `docs/besoin-consultations.md` (en préparation, pas encore de métier).

## Évolution

Ce document est la référence fonctionnelle. En cas de conflit avec une hypothèse orale, **ce fichier prime** une fois à jour. Tout changement de règle métier : mettre à jour ici + test(s) associés.
