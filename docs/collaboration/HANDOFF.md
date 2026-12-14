# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

- **Date** : 14/12/2026
- **Agent** : Claude Code (Opus 5.5)
- **Branche** : `phase-1/core` (créée depuis `main`, **non fusionnée**, non poussée)
- **Phase / lot** : phase 1, lot A1 — fondations du noyau (terminé, sauf le branchement Qt de T-009)

### Ce qui a été fait
- `core/errors.py` : `AeroStudyError` + sous-classes, chacune avec une clé de message i18n et ses paramètres.
- `core/paths.py` (repris de Noor, ADR-006) : `AppPaths`, `AEROSTUDY_DATA_DIR`, `venv_dir()`, erreur claire si un dossier ne peut pas être créé.
- `core/config.py` : réglages typés par section (`general`, `appearance`, `ai`), valeurs invalides remplacées par les valeurs par défaut et signalées, écriture atomique, fichier corrompu gardé à part, réinitialisation par section. Valeurs IA par défaut = options de Noor (4 096, 4 threads, sans réflexion), aucun nom de modèle en dur.
- `core/logs.py` : journal tournant, `crash.log` (thread principal, autres threads, messages Qt critiques ou fatals via `log_qt_message`), masquage des clés et jetons.
- `core/i18n.py` + `src/aerostudy/i18n/{fr,en}.json` : `Translator.t`, repli sur le français, clé affichée si absente.
- `core/tasks.py` : `TaskManager` (pool de 2 threads), progression, annulation coopérative, erreurs publiées avec leur clé de message.
- `core/events.py` : `EventBus` typé.
- `app/bootstrap.py` : `start()` → `Services`, `shutdown()` (annule les tâches, ferme le journal), avis traduits au démarrage (`notices`).
- `tests/test_architecture.py` : vérifie les règles de `docs/ARCHITECTURE.md` §3 sur le vrai code.

### Fichiers modifiés
- `src/aerostudy/core/*.py`, `src/aerostudy/app/bootstrap.py`, `src/aerostudy/i18n/*.json`, `tests/core/*`, `tests/app/*`, `tests/test_architecture.py`, fichiers de `docs/collaboration/`.

### État des tests
- ruff OK, pyright strict 0 erreur, pytest **136 réussis** (Python 3.13). Python 3.12 et la CI non exécutés.

### En cours / interrompu
- T-009 : il reste à brancher `qInstallMessageHandler` sur `aerostudy.core.logs.log_qt_message` quand Qt arrive (lot B1).
- T-018 : la fermeture de la base sera ajoutée à `Services.shutdown()` au lot A2.

### Prochaine étape
- Ketan relit la branche `phase-1/core` et la fusionne dans `main` s'il est d'accord.
- Lot A2 (T-015 à T-017) : SQLAlchemy 2 en WAL, Alembic, sauvegardes. Première dépendance d'exécution à ajouter : revérifier la version et la licence de SQLAlchemy et d'Alembic avant de les inscrire dans `pyproject.toml`.

### Message pour Claude Code
- Les événements du `EventBus` sont publiés **depuis le thread de la tâche** : au lot B1, l'adaptateur Qt doit les renvoyer vers le thread de l'interface (signal Qt avec connexion en file d'attente).
- Toute nouvelle clé i18n doit exister en fr et en en avec les mêmes `{paramètres}` ; `tests/core/test_i18n.py` vérifie aussi que chaque littéral passé à `.t(...)` ou à `message_key=` existe.
- Deux `except Exception` sont volontaires (`noqa: BLE001`) : limite d'une tâche et limite d'un abonné du bus. Les deux journalisent.
- L'éditeur peut afficher de faux diagnostics Pyright « import could not be resolved » ; la référence est `uv run pyright` (0 erreur).

### Message pour ChatGPT
- Rien pour l'instant.

### À vérifier par Ketan
- Relire et fusionner `phase-1/core` dans `main`.
- Confirmer l'identité Git des commits (adresse noreply GitHub).

---

## Sessions précédentes (archive)

- 14/12/2026 — Claude Code — phase 0 : inspection, décisions ADR-001 à ADR-012, squelette, CI, backlog (sur `main`).
- 14/12/2026 — création du kit par Claude (chat) : cahier des charges, règles, prompts, fichiers de collaboration, jetons de design.
