# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

- **Date** : 14/12/2026
- **Agent** : Claude Code (Opus 5.5)
- **Branche** : `main` (initialisation du dépôt, comme demandé par le prompt de phase 0)
- **Phase / lot** : phase 0 — inspection, architecture, initialisation (terminée)

### Ce qui a été fait
- Inspection de l'environnement : Windows 11 build 26300, 15,5 Go de RAM, 8 cœurs, Python 3.13.17 (pas de 3.12), uv 0.13.5, Git, Node 26, Ollama 0.40.22 avec `qwen3.5:4b` seulement, **Tesseract absent**, projet hors OneDrive.
- Inspection en lecture seule de `noor-local` et `moyennes-auriga-ipsa`, clonés dans `%TEMP%\aerostudy-inspect\` (hors du projet). 51 tests de Noor exécutés avec son venv : tous réussis. `calculer` reproduit Ma211 = 13,20 avec Node.
- Décisions validées par Ketan : ADR-001 à ADR-012 (Python 3.13 compatible 3.12, MIT, code de Noor repris sous MIT, cohabitation Ollama avec Noor, embeddings à mesurer, uv pour le dev, Piper externe seulement).
- `CLAUDE.md`, `SPEC.md` et `00_GUIDE.md` mis à jour (Python 3.13, décisions de §5 et §6, commandes réelles).
- Créés : `docs/ARCHITECTURE.md`, `docs/THIRD_PARTY_LICENSES.md`, `LICENSE` (MIT), `README.md`, `pyproject.toml`, `uv.lock`, `.python-version`, `.gitattributes`, squelette `src/aerostudy/` + `tests/`, `.github/workflows/ci.yml`, backlog T-007 à T-109.

### Fichiers modifiés
- Voir les commits `chore: add project brief and collaboration docs` et suivants (`git log`).

### État des tests
- `uv run ruff check .` : OK · `uv run ruff format --check .` : OK · `uv run pyright` : 0 erreur · `uv run pytest -q` : 39 réussis. Python 3.13 seulement en local ; Python 3.12 et la CI GitHub **non exécutés** (aucun push).

### En cours / interrompu
- Rien.

### Prochaine étape
- Phase 1, lot A1 (T-007 à T-014, T-018) : coller `docs/prompts/PHASE_1_socle.md` dans une nouvelle session, sur une branche `phase-1/core`.

### Message pour Claude Code
- Les tests utilisent `tests/conftest.py`, qui redirige `AEROSTUDY_DATA_DIR` vers un dossier temporaire (avec espace et accent) pour **chaque** test : à conserver.
- pyright est en mode **strict** ; ruff interdit les `except` nus et les imports relatifs ; un `TODO` doit citer sa tâche.
- Rajouter `scripts` dans `[tool.pyright] include` dès que `scripts/` existe (lot B1).
- Le faux Ollama de Noor (`tests/test_local.py`, classe `FakeOllama`) est la base prévue pour les tests du badge IA (T-023) et de `OllamaProvider` (ADR-006).
- Jamais d'option qui accepte des conditions à la place de Ketan (`--accept-source-agreements`…). Chaque mesure précise si Noor tournait.
- Identité Git du dépôt (locale, pas globale) : `Ketan <Ketan-070707@users.noreply.github.com>` pour ne pas publier d'adresse personnelle ; à confirmer par Ketan.

### Message pour ChatGPT
- Rien pour l'instant. Rôle prévu : relecture des branches et second avis sur les formules (T-080).

### À vérifier par Ketan
- Relire le backlog (`TASKS.md`, T-006 « en revue ») et `docs/ARCHITECTURE.md`.
- Confirmer l'identité Git des commits (adresse noreply GitHub).
- Phase 2 : installer Tesseract et télécharger les modèles d'embedding (T-043) ; Claude Code redonnera les commandes à ce moment-là.

---

## Sessions précédentes (archive)

- 14/12/2026 — création du kit par Claude (chat) : cahier des charges, règles, prompts, fichiers de collaboration, jetons de design.
