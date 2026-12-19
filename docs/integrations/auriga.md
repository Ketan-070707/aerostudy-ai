# T-093 — Proposition de bouton « Exporter pour AeroStudy »

**Statut — proposition à valider par Ketan.** Le bouton décrit ici reste à développer dans le [script Tampermonkey de moyennes](https://github.com/Ketan-070707/moyennes-auriga-ipsa). Aucun essai sur un compte IPSA ni sur une page Auriga réelle n’a été effectué. Seul l’import local de données fictives peut être vérifié dans AeroStudy à ce stade.

## Parcours proposé

1. Dans le panneau des moyennes, placer **Exporter pour AeroStudy** près du choix du semestre. Utiliser uniquement les évaluations déjà disponibles dans le script pour la période choisie. Afficher la période et le nombre de lignes. Si le relevé semble incomplet, prévenir l’utilisateur avant le téléchargement. Désactiver le bouton si aucune ligne n’est disponible.
2. Au clic, créer un fichier JSON UTF-8 nommé `aerostudy-notes.json` dans le navigateur, avec un `Blob` et un lien de téléchargement local. Libérer l’URL temporaire après usage. Ne déclencher ni requête réseau ni synchronisation automatique. Exclure les simulations et les moyennes calculées pour éviter de les compter comme des notes.
3. Dans AeroStudy, ouvrir **Organiser → Notes et progrès → Mes notes → Importer**. Vérifier la période du préréglage, les colonnes, les notes et les lignes « À rattacher ». Après une modification de colonnes, cliquer sur **Vérifier les lignes**, puis confirmer l’ajout ou annuler.

**L’import ajoute des lignes.** Réimporter le même fichier crée des doublons. Pour actualiser un carnet déjà rempli, ne sélectionner que les nouvelles évaluations à la source ou corriger les notes existantes dans AeroStudy.

## Format proposé

L’export produit un objet contenant un tableau `notes`. Chaque objet représente une évaluation. Les noms ci-dessous permettent la correspondance automatique des colonnes.

| Champ | Valeur proposée |
| --- | --- |
| `libelle` | Code matière exact si disponible, sinon libellé de l’évaluation. Conserver les matières inconnues pour un rattachement manuel. |
| `type` | Type d’épreuve, par exemple `Partiel`, `Devoir sur table` ou `TP`. L’import reconnaît aussi `DS`. |
| `note` | Nombre fini de 0 à 20, sans arrondi supplémentaire. Utiliser `null` pour une note manquante ou une absence. Conserver un zéro réel. |
| `date` | Date de l’épreuve au format `AAAA-MM-JJ` si connue, sinon `null`. Ne pas substituer la date d’export. |
| `statut` | `real` pour une évaluation ordinaire, `excused` pour une absence justifiée, `absent` pour une absence injustifiée. Ne pas déduire une absence d’une case vide. |

Si le barème sur 20 ou la justification d’une absence est ambigu, signaler la ligne pour vérification avant export. Ne pas convertir silencieusement une note sur un autre barème. Respecter les limites actuelles de 5 000 000 octets par fichier, 5 000 lignes au total dans le carnet, 64 colonnes et 500 caractères par cellule.

### Exemple fictif

```json
{
  "notes": [
    {"libelle": "Ma211", "type": "Partiel", "note": 12, "date": "2026-10-12", "statut": "real"},
    {"libelle": "Ma211", "type": "DS", "note": 15, "date": "2026-11-03", "statut": "real"},
    {"libelle": "Ma211", "type": "TP", "note": null, "date": "2026-11-10", "statut": "excused"}
  ]
}
```

Avec le préréglage indicatif IPSA Aéro 2 S1 2026-2027, Ma211 doit afficher **13,20/20**. Les deux notes ont pour coefficients 3 et 2. Le TP compte comme une absence justifiée sans modifier la moyenne. Ce résultat ne préjuge pas de la validation du semestre.

## Confidentialité et vérifications avant diffusion

- Générer les objets avec les cinq champs autorisés uniquement. Exclure nom, matricule, identifiants, cookies, jetons, URL de session et contenu brut de la page. Le fichier contient des notes personnelles en clair. Le conserver localement et le supprimer des téléchargements après import si inutile.
- Tester le futur bouton sur des données fictives, puis, avec accord, vérifier la période, la pagination et les filtres sur Auriga. Comparer le nombre de lignes et les valeurs au relevé affiché. Vérifier qu’un clic produit un seul fichier, sans doublons de rendu ni communication réseau.
- Importer l’exemple dans un profil de test vide et contrôler le résultat indiqué. Tester également une note nulle, une note manquante, un libellé accentué, une matière inconnue et les deux statuts d’absence. Vérifier qu’une note de 21 bloque le lot et qu’une annulation laisse le carnet intact.
- Contrôler le contenu du fichier avant de proposer la modification du script à Ketan. Toute intervention dans le dépôt externe nécessite son accord.

Références locales — [cahier des charges §8.14](../SPEC.md), [guide des notes](../../README.fr.md#notes-et-progrès), [lecture et validation](../../src/aerostudy/grades/imports.py), [correspondance des colonnes](../../src/aerostudy/ui/screens/grade_import.py) et [tests du carnet](../../tests/grades/test_book.py).
