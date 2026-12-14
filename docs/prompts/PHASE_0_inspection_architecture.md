# Phase 0 — Inspection, architecture et initialisation

> À coller dans Claude Code, ouvert sur le dossier `aerostudy-ai`. Une seule session suffit normalement.

---

Tu démarres le projet **AeroStudy AI**. Avant toute chose, lis en entier : `CLAUDE.md`, `docs/SPEC.md`, `docs/design/README.md` et tous les fichiers de `docs/collaboration/`. Ouvre aussi le PDF de `docs/design/` et regarde ses 6 pages.

## Objectif de la phase

Vérifier l'environnement, inspecter mes dépôts existants, confirmer les décisions techniques de `SPEC.md` §5 et initialiser le dépôt. **Aucune fonctionnalité dans cette phase.**

## Étape 1 — Inspecter l'environnement (sans rien installer)

Relève et note : version de Windows, interpréteurs Python disponibles (`py -0p`), Git, Node.js (facultatif), Ollama (`ollama --version`, `ollama list`, `ollama ps`), Tesseract (version et langues installées), RAM, nombre de cœurs, espace disque libre, et si le dossier du projet est synchronisé par OneDrive.
S'il manque quelque chose, **ne l'installe pas** : donne-moi la commande ou le lien, et attends mon accord.

## Étape 2 — Inspecter mes dépôts (lecture seule)

Clone dans un dossier temporaire **hors du projet** (par exemple `%TEMP%\aerostudy-inspect\`) :
- https://github.com/Ketan-070707/noor-local
- https://github.com/Ketan-070707/moyennes-auriga-ipsa

Pour Noor : évalue précisément les composants cités dans `SPEC.md` §8.18 (qualité, tests, dépendances, ce qu'il faudrait adapter). Ne copie rien pour l'instant.
Pour `moyennes-auriga-ipsa` : décris la structure des données (`UES`, `POIDS_DEFAUT`, `calculer`) en vue du portage en Python en phase 5.
Ne modifie jamais ces dépôts.

## Étape 3 — Vérifier les décisions techniques

Pour chaque ligne de `SPEC.md` §5, confirme ou propose mieux, **en vérifiant** les versions actuelles, le support de Windows et de Python 3.12, la licence et le poids. En particulier :
- QtPdf et QtWebEngine sont-ils bien fournis par les wheels PySide6 pour Windows ? Quel surcoût en RAM pour QtWebEngine (mesure-le si c'est possible) ?
- PyMuPDF (AGPL) ou pypdfium2 + pdfplumber : ta recommandation et son impact sur la licence du projet.
- Licence actuelle de Piper.
- Modèles Ollama : liste ceux qui sont installés ; propose un modèle de discussion et un modèle d'embedding **multilingue** dont tu as vérifié l'existence. N'invente aucun nom.
- `venv + pip` (comme Noor) ou `uv`.

## Étape 4 — Présenter le plan et ATTENDRE ma validation

Un seul message structuré :
1. Environnement : ce qui est prêt, ce qui manque.
2. Réutilisation de Noor : quoi, comment, avec quelles adaptations.
3. Décisions : tableau (sujet, choix, raison, alternative écartée).
4. Licence proposée pour le projet et pourquoi.
5. Arborescence du dépôt.
6. Principaux risques techniques et comment tu les limites.
7. Découpage de la phase 1 en lots de la taille d'une session.

**Arrête-toi là et attends ma réponse.**

## Étape 5 — Après ma validation seulement

- `git init` si besoin, branche `main`, premier commit des fichiers du kit (`chore: add project brief and collaboration docs`).
- `docs/ARCHITECTURE.md` : schéma Mermaid des couches et modules, dépendances autorisées, flux principaux (import → extraction → index → recherche → réponse citée ; moteur scientifique → corrigé d'exercice).
- `docs/collaboration/DECISIONS.md` : une entrée courte par décision (contexte, décision, conséquences).
- `docs/collaboration/TASKS.md` : backlog des phases 1 à 7 en tâches `T-001`, `T-002`… avec phase, module, priorité et critère de fin vérifiable.
- `docs/THIRD_PARTY_LICENSES.md` : dépendances prévues et leurs licences.
- `pyproject.toml` (métadonnées, ruff, pytest, pyright), arborescence `src/aerostudy/` avec les sous-paquets de `CLAUDE.md`, `tests/` avec un premier test qui passe vraiment.
- `.github/workflows/ci.yml` : `windows-latest`, Python 3.12, ruff, pyright, pytest.
- Lance ruff, pyright et pytest en local et note les résultats réels.

## Hors périmètre

Aucune interface, aucune fonctionnalité, aucune installation de logiciel sans mon accord, aucun push.

## Fin de session

Protocole de fin de session de `CLAUDE.md` : fichiers de collaboration à jour, commits, rapport.
