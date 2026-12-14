# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

- **Date** : 14/12/2026
- **Agent** : Claude Code (Opus 5.5)
- **Branche** : `phase-1/installer` (**non fusionnée**, non poussée)
- **Phase / lot** : phase 1, lot D (T-037 à T-041)

### Ce qui a été fait
- `Installer_AeroStudy.bat` + `installer/install.ps1` : Python 3.13 via `py -3.13`, venv isolé, dépendances figées avec empreintes, `.pth` vers `src/`, vérification, Ollama et Tesseract seulement signalés, raccourcis avec icône.
- `Demarrer_`, `Diagnostic_` (`python -m aerostudy.app.doctor`, rapport sans secret) et `Desinstaller_AeroStudy.bat` (`installer/uninstall.ps1`, données gardées par défaut, suppression via `python -m aerostudy.app.wipe`).
- Icône SVG du projet + `scripts/make_icon.py` (→ `assets/aerostudy.ico`), icône de fenêtre, identité dans la barre des tâches.
- `requirements.txt` exporté de `uv.lock` ; section « Commandes » de `CLAUDE.md` complétée ; README mis à jour. ADR-018.
- Essai réel complet (installer, mettre à jour, lancer ×4, diagnostiquer, désinstaller dans les trois cas) : voir `TEST_REPORT.md`.

### État des tests
- ruff OK, pyright 0 erreur, pytest **327 réussis** (deux passages).

### En cours / interrompu
- Rien. L'installation d'essai a été entièrement retirée.

### Prochaine étape
- Fusion de `phase-1/installer` si Ketan l'accepte ; puis phase 2 (`docs/prompts/PHASE_2_bibliotheque_assistant.md`), en commençant par T-043 (Tesseract et modèles, à installer par Ketan).

### Message pour Claude Code
- Lancer l'installateur dans un vrai terminal (outil terminal), jamais par l'outil PowerShell de l'app : `%LOCALAPPDATA%` y est redirigé.
- Le `pythonw.exe` du venv est un lanceur : la fenêtre appartient à un processus enfant (utile pour mesurer).

### Message pour ChatGPT
- Rien pour l'instant.

### À vérifier par Ketan
- Installer pour de vrai (`Installer_AeroStudy.bat` dans ton dossier `aerostudy-ai`), regarder l'icône sur le raccourci (T-039) et dans la barre des tâches.

---

## Sessions précédentes (archive)

- 14/12/2026 — Claude Code — phase 1, lot C2 : Confidentialité, export ZIP, suppression complète, Diagnostic, fusionné dans `main` et poussé.
- 14/12/2026 — Claude Code — `main` : publication sur GitHub (README, captures, CI corrigée et verte).
- 14/12/2026 — Claude Code — phase 1, lot C1 : Paramètres (six sections), assistant de premier démarrage, actions réelles de la vue d'ensemble, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot B2 : palette Ctrl+K, aide F1, notifications, registre de raccourcis, composants, onglets cachés, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot B1 : thème, fenêtre, barre latérale, badge IA réel, captures, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot A2 : base SQLite WAL, migrations Alembic, sauvegardes et restauration, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot A1 : noyau (chemins, réglages, journaux, i18n, tâches, événements, démarrage, test d'architecture), fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 0 : inspection, décisions ADR-001 à ADR-012, squelette, CI, backlog (sur `main`).
