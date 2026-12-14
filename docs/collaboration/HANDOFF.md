# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Session en cours (interrompue : limite d'usage)

- **Branche** : `phase-1/ui-shell` (non fusionnée, non poussée), lot B1.
- **Fait et testé** : thème clair/sombre/système (QSS depuis les jetons), Inter + Lucide embarqués avec licences, fenêtre qui mémorise son état (`window.ini`), barre latérale repliable (Ctrl+B), badge IA réel (`GET /api/tags`), vue d'ensemble minimale, point d'entrée `aerostudy` / `python -m aerostudy`, messages Qt vers le journal (fin de T-009), `scripts/screenshots.py`. 220 tests passent, ruff et pyright OK.
- **Corrigé** : vert « succès » du thème clair `#18805A` → `#167A55` (4,37:1 sur son badge, sous AA).
- **Reste à faire** : TASKS (T-009, T-019 à T-025), PROJECT_STATE, TEST_REPORT, THIRD_PARTY_LICENSES (PySide6-Essentials, pytest-qt utilisés), ADR-014 (ressources dans `src/aerostudy/assets/` pour qu'elles soient dans le paquet) ; lancement réel sous Windows (pas seulement offscreen) ; rapport de fin de session.

---

## Dernière session

- **Date** : 14/12/2026
- **Agent** : Claude Code (Opus 5.5)
- **Branche** : `phase-1/database`, fusionnée dans `main` le 14/12/2026, non poussée
- **Phase / lot** : phase 1, lot A2 — base de données, migrations, sauvegardes (terminé)

### Ce qui a été fait
- Dépendances d'exécution ajoutées après revérification (version, licence, wheels) : SQLAlchemy 2.1.10, Alembic 1.20.1 (+ Mako, MarkupSafe, typing-extensions). `docs/THIRD_PARTY_LICENSES.md` à jour.
- `database/engine.py` : `Database` (WAL, clés étrangères, `busy_timeout`, `BEGIN` explicite pour un DDL transactionnel), `session()` = une unité de travail (commit ou rollback).
- `database/migrate.py` + `database/migrations/` : Alembic sans `alembic.ini`, migration `0001` (table `app_meta`), mise à jour en une seule transaction, refus d'une base plus récente.
- `database/backups.py` : `BackupManager` (copie par l'API de sauvegarde SQLite, `integrity_check`, rotation par raison, restauration avec copie `pre-restore`).
- `database/service.py` : `DatabaseService` (ouverture + migration précédée d'une sauvegarde, `app_meta`, sauvegarde périodique, restauration puis migration).
- `core/config.py` : nouvelle section `data` (`backup_interval_hours` = 24, `backups_to_keep` = 10).
- `app/bootstrap.py` : la base est ouverte et migrée au démarrage, sauvegarde automatique en tâche de fond (`Services.startup_backup`), base fermée à l'arrêt.
- ADR-013 dans `DECISIONS.md`.

### Fichiers modifiés
- `pyproject.toml`, `uv.lock`, `src/aerostudy/database/*`, `src/aerostudy/core/{config,errors}.py`, `src/aerostudy/app/bootstrap.py`, `src/aerostudy/i18n/*.json`, `tests/database/*`, `tests/app/test_bootstrap.py`, docs.

### État des tests
- ruff OK, pyright strict 0 erreur, pytest **175 réussis** (3 passages identiques), Python 3.13. Python 3.12 et la CI non exécutés.

### En cours / interrompu
- Rien. Reste de T-009 : brancher `qInstallMessageHandler` sur `log_qt_message` au lot B1.

### Prochaine étape
- Branche `phase-1/database` relue et fusionnée par Ketan.
- Lot B1 (T-019 à T-025 + fin de T-009) : thème QSS clair / sombre, Inter + Lucide, fenêtre principale, barre latérale, en-tête avec badge IA réel, `scripts/screenshots.py` et premiers tests pytest-qt **dès ce lot**. PySide6 6.12.1 à ajouter (revérifier version et licence). Premier lot avec interface : captures clair / sombre en 1280×800 et 1920×1080 à vérifier.

### Message pour Claude Code
- Une nouvelle migration = un fichier `src/aerostudy/database/migrations/versions/000N_<nom>.py` (modèle `script.py.mako`, `down_revision` = révision précédente) **et** les modèles correspondants dans `models.py` ; `tests/database/test_migrate.py::test_models_match_migrations` vérifie la cohérence.
- Pour tester une migration qui échoue, utiliser la fixture `add_revision` de `tests/database/conftest.py`.
- `DatabaseService.restore()` ferme puis rouvre le moteur : au lot C1, l'écran de restauration devra demander confirmation et prévenir que l'interface se recharge.
- Les sauvegardes peuvent tourner pendant que la base est ouverte (API de sauvegarde en ligne) : pas besoin de fermer le moteur.

### Message pour ChatGPT
- Rien pour l'instant.

### À vérifier par Ketan
- Rien de bloquant.
- Confirmer l'identité Git des commits (adresse noreply GitHub).

---

## Sessions précédentes (archive)

- 14/12/2026 — Claude Code — phase 1, lot A1 : noyau (chemins, réglages, journaux, i18n, tâches, événements, démarrage, test d'architecture), fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 0 : inspection, décisions ADR-001 à ADR-012, squelette, CI, backlog (sur `main`).
- 14/12/2026 — création du kit par Claude (chat) : cahier des charges, règles, prompts, fichiers de collaboration, jetons de design.
