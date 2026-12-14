# Rapport de tests

> Une entrée par session, la plus récente en haut. **Uniquement des résultats réellement obtenus**, avec la commande exacte.
> Un test non exécuté s'écrit « non exécuté », jamais « OK ».

---

## Modèle d'entrée

### <date> — <agent> — branche `<branche>` — commit `<hash court>`

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `ruff check .` | … |
| Formatage | `ruff format --check .` | … |
| Types | `pyright` | … |
| Tests | `pytest -q` | X passés, Y échoués, Z ignorés (durée) |
| CI GitHub | — | verte / rouge / non poussée |

**Vérification visuelle** : écrans capturés, comparés à quelle maquette, défauts trouvés et corrigés.

**Mesures** (si faites) : démarrage, RAM au repos, RAM avec modèle, premier token, rappel à 5 du RAG… avec la configuration.

**Remarques** : tests ajoutés, tests désactivés et pourquoi.

---

## Historique

### 14/12/2026 — Claude Code — branche `phase-1/database` — phase 1, lot A2

Environnement : Windows 11 build 26300, Python 3.13.17 (`.venv` uv), SQLAlchemy 2.1.10, Alembic 1.20.1. Noor lancé pendant la session.

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed! |
| Formatage | `uv run ruff format --check .` | OK |
| Types | `uv run pyright` | 0 errors, 0 warnings, 0 informations (strict) |
| Tests | `uv run pytest -q` | 175 passés, 0 échoué, 0 ignoré (8,9 à 11,0 s) |
| Stabilité | `uv run pytest -q` ×3 | 175 passés à chaque fois |
| Python 3.12 | — | non exécuté (non installé ; prévu en CI) |
| CI GitHub | — | non poussée |

**Vérification visuelle** : sans objet (aucune interface dans ce lot).

**Mesures** : aucune.

**Remarques** : tests ajoutés dans `tests/database/` (moteur et DDL transactionnel, migrations pas à pas et depuis la révision précédente avec données, échec de migration annulé entièrement, base plus récente refusée sans modification, sauvegardes d'une base WAL ouverte, rotation, restauration et annulation de la restauration) et dans `tests/app/test_bootstrap.py` (base prête au démarrage, première sauvegarde automatique, fichier libéré à l'arrêt, démarrage refusé proprement).

### 14/12/2026 — Claude Code — branche `phase-1/core` — phase 1, lot A1

Environnement : Windows 11 build 26300, Python 3.13.17 (`.venv` uv). Noor lancé pendant la session.

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed! |
| Formatage | `uv run ruff format --check .` | OK (après `ruff format`) |
| Types | `uv run pyright` | 0 errors, 0 warnings, 0 informations (strict) |
| Tests | `uv run pytest -q` | 136 passés, 0 échoué, 0 ignoré (≈ 2,3 s) |
| Stabilité | `uv run pytest -q tests/core` ×3 | 65 passés à chaque fois |
| Paquet | `uv build --wheel` | les catalogues `i18n/fr.json` et `en.json` sont bien dans la roue |
| Python 3.12 | — | non exécuté (non installé ; prévu en CI) |
| CI GitHub | — | non poussée |

**Vérification visuelle** : sans objet (aucune interface dans ce lot).

**Mesures** : aucune.

**Remarques** : tests ajoutés : `tests/core/` (chemins, réglages, journaux, i18n, tâches, événements), `tests/app/test_bootstrap.py`, `tests/test_architecture.py`. Annulation d'une tâche en cours mesurée par test : < 1 s.

### 14/12/2026 — Claude Code — branche `main` — phase 0

Environnement : Windows 11 Famille build 26300, Python 3.13.17 (`.venv` créé par `uv sync --python 3.13 --no-python-downloads`), uv 0.13.5. Noor lancé pendant la session.

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed! |
| Formatage | `uv run ruff format --check .` | 63 files already formatted |
| Types | `uv run pyright` | 0 errors, 0 warnings, 0 informations (mode strict) |
| Tests | `uv run pytest -q` | 39 passés, 0 échoué, 0 ignoré (0,42 s) |
| Python 3.12 | — | non exécuté (3.12 non installé ; prévu en CI) |
| CI GitHub | — | non poussée (aucun push) |

**Vérification visuelle** : sans objet (aucune interface).

**Mesures** :
- Surcoût mémoire de QtWebEngine (PySide6 6.12.1 du venv de Noor, une `QWebEngineView` avec une page simple, mémoire privée USS du processus et de `QtWebEngineProcess.exe`) : 19,7-21,1 Mo sans WebEngine → 115,8-140,6 Mo avec, soit **+95 à +120 Mo** (3 mesures). Noor lancé.
- Tests de Noor (lecture seule, copie temporaire, venv de Noor) : `python -m unittest tests.test_local tests.test_core` → 51 tests, OK (9,3 s).
- `calculer` de `moyennes-auriga-ipsa` avec Node 26 : Ma211 (Partiel 12, DS 15) → 13,2.

**Remarques** : tests ajoutés : `tests/test_package.py` (version cohérente avec `pyproject.toml`, 18 sous-paquets importables et documentés, arborescence de tests en miroir, isolation du dossier de données).
