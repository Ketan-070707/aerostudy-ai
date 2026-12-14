# Bugs connus

> Tout défaut constaté et non corrigé dans la même session est inscrit ici. Un bug corrigé garde sa ligne, avec la cause trouvée et le test ajouté.

Gravité : `bloquant` (perte de données, plantage, résultat scientifique faux) · `majeur` (fonction inutilisable) · `mineur` (gêne) · `cosmétique`

| ID | Gravité | Module | Description | Reproduction | Statut | Cause / correction |
|---|---|---|---|---|---|---|
| B-001 | mineur | SOC (tests) | `uv run pytest -q` lancé sans `QT_QPA_PLATFORM=offscreen`, pendant que `scripts/screenshots.py` tournait, ne s'est pas terminé (plus de 2 h, processus arrêté). Relancé seul en mode `offscreen` : 282 réussis en 66 s | Lancer pytest sans `offscreen` en même temps que les captures (14/12/2026) | ouvert | Cause non cherchée : probablement une fenêtre ou une boîte de dialogue réelle restée ouverte. En attendant, lancer les tests avec `QT_QPA_PLATFORM=offscreen` (comme la CI) et jamais en même temps que les captures |
