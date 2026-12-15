# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

- **Date** : 15/12/2026
- **Agent** : Claude Code (Opus 5.5)
- **Branche** : `phase-2/library-screen` (non fusionnée, non poussée)
- **Phase / lot** : phase 2, lot C (T-048 interface, T-053, T-054)

### Ce qui a été fait
- `ui/screens/library.py` : écran Bibliothèque (import par boutons et glisser-déposer, progression, annulation, rapport ; liste et grille ; filtres ; recherche sur les métadonnées ; aperçu ; métadonnées ; versions ; suppression ; ouverture d'une copie en lecture seule).
- `documents/classify.py` (classement proposé), `documents/preview.py` (pages PDF en PNG), API de métadonnées dans `library.py`, migration 0004.
- Documents récents sur la Vue d'ensemble ; taille maximale d'import dans Paramètres > Données.
- 12 icônes dessinées pour le projet. ADR-022.

### État des tests
- ruff OK, pyright 0 erreur, pytest **522 réussis** ; captures vérifiées en clair et en sombre.

### En cours / interrompu
- Rien.

### Prochaine étape
- Lot C2 (annotations et surlignage des PDF, T-055) ou lot D (recherche : FTS5, embeddings, rappel à 5), au choix de Ketan.

### Message pour Claude Code
- Les remplacements de texte contenant des antislashs, `\n` ou des accents passés par un script dans le shell Bash se sont encore abîmés pendant ce lot : passer par l'outil d'édition pour ces lignes-là.
- Les tests d'interface ne montrent pas la fenêtre : attendre avec `isVisibleTo(parent)`, jamais `isVisible()`.
- Tesseract est trouvé aussi dans les tests d'interface (installé sur cette machine) : les assertions doivent être vraies avec et sans lui (CI).

### Message pour ChatGPT
- Rien pour l'instant.

### À vérifier par Ketan
- Lancer l'application (`uv run aerostudy`), importer un vrai dossier de cours par glisser-déposer et regarder si le classement proposé est juste.

---

## Sessions précédentes (archive)

- 15/12/2026 — Claude Code — phase 2, lot B2 : OCR, tableaux, chapitres, zones mathématiques, reprise, plus deux correctifs de sécurité ; fusionné dans `main` et poussé.
- 14-15/12/2026 — Claude Code — phase 2, lot B1 : import sûr et extraction du texte, plus correction de sécurité (contrôle de la copie privée), fusionné dans `main` et poussé.
- 14/12/2026 — Claude Code — phase 2, lot A : corpus fictif et jeu d'évaluation de 43 questions, fusionné dans `main` et poussé.
- 14/12/2026 — Claude Code — phase 1, lot D : installateur sans uv, démarrage, diagnostic, désinstallation, icône, fusionné dans `main` et poussé.
- 14/12/2026 — Claude Code — phase 1, lot C2 : Confidentialité, export ZIP, suppression complète, Diagnostic, fusionné dans `main` et poussé.
- 14/12/2026 — Claude Code — `main` : publication sur GitHub (README, captures, CI corrigée et verte).
- 14/12/2026 — Claude Code — phase 1, lot C1 : Paramètres (six sections), assistant de premier démarrage, actions réelles de la vue d'ensemble, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot B2 : palette Ctrl+K, aide F1, notifications, registre de raccourcis, composants, onglets cachés, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot B1 : thème, fenêtre, barre latérale, badge IA réel, captures, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot A2 : base SQLite WAL, migrations Alembic, sauvegardes et restauration, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot A1 : noyau (chemins, réglages, journaux, i18n, tâches, événements, démarrage, test d'architecture), fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 0 : inspection, décisions ADR-001 à ADR-012, squelette, CI, backlog (sur `main`).
