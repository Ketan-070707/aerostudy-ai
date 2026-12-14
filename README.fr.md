# AeroStudy AI

> **🚧 En cours de développement — phase 1 sur 7.** Le socle de l'application est en construction. Il n'y a encore aucune fonctionnalité de révision. Ce qui suit décrit ce qui tourne aujourd'hui, puis ce qui est prévu.

[English version](README.md)

AeroStudy AI est une application de bureau Windows (Python + PySide6) pensée pour aider un étudiant en école d'ingénieurs à réviser : bibliothèque de cours, assistant IA local qui cite ses sources, moteurs scientifiques déterministes (maths, aéronautique, RDM, électronique), flashcards à répétition espacée, examens blancs, planning et moyennes.

Je suis étudiant en 2e année à l'IPSA et je la construis d'abord pour mes propres révisions.

Principes : local et privé par défaut (IA locale via Ollama, aucune télémétrie), calculs faits par des moteurs déterministes et jamais par un modèle de langage seul, rien d'affiché à l'écran qui ne soit réel.

## Ce qui marche aujourd'hui

Seulement le socle (phase 1, en cours) :

- Une fenêtre principale avec thèmes clair et sombre, barre latérale repliable (Ctrl+B) et badge IA qui indique si un serveur Ollama local répond vraiment.
- Une vue d'ensemble avec l'état réel des services (IA, base, dossier de données) et des actions qui n'apparaissent que si elles servent.
- Un écran Paramètres (Ctrl+,) : général, apparence, IA locale (liste les modèles réellement installés), confidentialité, données et sauvegardes (sauvegarde et restauration depuis l'interface), raccourcis modifiables.
- Un assistant de premier démarrage : langue, thème, profil, détection d'Ollama et de Tesseract, choix du modèle.
- Une palette de commandes (Ctrl+K), l'aide des raccourcis (F1), des notifications.
- En coulisses : base SQLite locale (WAL) avec migrations Alembic, sauvegarde avant chaque migration, sauvegarde automatique quotidienne avec rotation ; réglages, journaux avec masquage des secrets, traductions français/anglais, tâches de fond annulables.
- 282 tests automatiques (pytest, pytest-qt), ruff et pyright en mode strict, exécutés en local sous Python 3.13.

Reste à faire en phase 1 : écran Confidentialité, export et suppression des données, diagnostic, installateur.

## Captures

| Vue d'ensemble (sombre) | Paramètres (clair) |
|---|---|
| ![Vue d'ensemble, thème sombre](docs/screenshots/overview-dark-1280x800.png) | ![Paramètres, thème clair](docs/screenshots/settings-light-1280x800.png) |

![Palette de commandes, thème sombre](docs/screenshots/palette-dark.png)

Produites par `scripts/screenshots.py` sur un dossier de données neuf et vide.

## Feuille de route (prévue, pas encore faite)

| Phase | Contenu prévu |
|---|---|
| 2 | Bibliothèque de cours, extraction de texte, OCR, recherche, assistant IA local avec citations |
| 3 | Moteurs scientifiques et laboratoires : maths, aéronautique, RDM, électronique |
| 4 | Flashcards FSRS, fiches et exports, exercices, mode partiel |
| 5 | Notes et moyennes, planning, Pomodoro, import de calendrier (ICS), tableau de bord complet |
| 6 | Extensions facultatives : API OpenAI / Anthropic, voix, khôlle orale |
| 7 | Mesures de performance, packaging, documentation, première version publique |

Cahier des charges complet : [`docs/SPEC.md`](docs/SPEC.md) · architecture : [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · état actuel : [`docs/collaboration/PROJECT_STATE.md`](docs/collaboration/PROJECT_STATE.md).

## Lancer en développement

Nécessite Windows 10/11, Python 3.13 (3.12 pris en charge) et [uv](https://docs.astral.sh/uv/). Ollama est facultatif : sans lui, l'application indique que l'IA locale n'est pas disponible.

```powershell
uv sync
uv run aerostudy
```

Vérifications :

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest -q
```

## Méthode de travail

Je développe ce projet avec deux assistants IA, **Claude Code** (développeur principal) et **ChatGPT** (relecteur et développeur d'appoint sur ses propres branches `codex/`). J'écris le cahier des charges, je prends les décisions, je relis et je fusionne.

Les règles communes sont dans [`CLAUDE.md`](CLAUDE.md) et [`AGENTS.md`](AGENTS.md). Le relais entre les sessions passe par [`docs/collaboration/`](docs/collaboration/) : état du projet, tâches, décisions (ADR), bugs connus, rapports de tests et note de passage de relais écrite à la fin de chaque session.

## Licence

MIT — voir [`LICENSE`](LICENSE). Composants tiers (police Inter, icônes Lucide, bibliothèques Python) : [`docs/THIRD_PARTY_LICENSES.md`](docs/THIRD_PARTY_LICENSES.md).
