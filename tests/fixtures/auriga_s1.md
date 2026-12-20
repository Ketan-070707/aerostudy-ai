# Moyennes indicatives IPSA Aéro 2 – S1 – 2026-2027

Les 15 scénarios de `auriga_s1.json` utilisent des notes fictives. Les résultats proviennent de la fonction exportée `calculer` du [script de référence à la révision retenue](https://github.com/Ketan-070707/moyennes-auriga-ipsa/blob/e771ae7a18426f37de7b209e205b6c41f7929ffa/moyennes-auriga-ipsa.user.js#L91-L121). Ce jeu ne définit aucune règle officielle de validation.

## Reproduire sous PowerShell

Depuis la racine d’AeroStudy avec Git et Node.js (v26.15.0 utilisée pour la génération), préparer une copie temporaire. Si une copie locale contient déjà le commit indiqué, affecter directement son chemin à `$ref`.

```powershell
$ref = Join-Path $env:TEMP ("auriga-reference-" + [guid]::NewGuid())
git clone --no-checkout https://github.com/Ketan-070707/moyennes-auriga-ipsa.git $ref
node scripts/make_grade_fixtures.mjs $ref --check
```

Le contrôle lit le fichier depuis le commit épinglé, vérifie son SHA-256 et compare le JSON sans modifier les fichiers. Le générateur ignore les changements locaux du clone. Aucune connexion à Auriga. Pour régénérer explicitement le fichier dans AeroStudy puis vérifier le résultat hors ligne, utiliser les commandes suivantes.

```powershell
node scripts/make_grade_fixtures.mjs $ref
node scripts/make_grade_fixtures.mjs $ref --check
.venv/Scripts/python -m pytest -q tests/grades
```

## Contrat pour T-091

Chaque cas applique `overrides` sur `defaultWeights` puis passe les `notes` déjà numériques à `calculer`. Les types sont déjà identifiés. Le traitement des chaînes à virgule et des absences relève de l’import. Une note absente est omise et un zéro explicite est conservé.

- `units` décrit les UE et leurs matières. Les objets JavaScript contiennent des références circulaires, seules les données utiles sont projetées.
- `expected.assignments` donne le code matière à chaque position d’entrée, ou `null` pour une note non rattachée.
- `expected.subjects` et `expected.units` conservent les moyennes sans arrondi et la complétude des UE. `null` signifie qu’aucune moyenne n’est calculable.
- `expected.generale` et `expected.ectsPris` couvrent les UE prises en compte. Comparer les flottants avant arrondi avec une tolérance numérique, et les codes, états et valeurs absentes exactement.

La fonction JavaScript attribue un poids de 1 à un type inconnu. Un coefficient nul neutralise une épreuve. Voltaire garde sa moyenne de matière et ne contribue pas à la moyenne de l’UE.
