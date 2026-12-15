# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

- **Date** : 15/12/2026
- **Agent** : Claude Code (Opus 5.5)
- **Branche** : `phase-2/pdf-annotations` (non fusionnée, non poussée ; `main` a le lot C fusionné, non poussé)
- **Phase / lot** : phase 2, lot C2 (T-055)

### Ce qui a été fait
- `documents/preview.py` : `select_text` retrouve le texte d'une page PDF sous un cadre, ligne par ligne, avec un rectangle par ligne (fractions de la page).
- `database/models.py` : table `pdf_annotations` (migration 0005) ; `library.py` : `annotations`, `add_annotation`, `update_annotation_note`, `delete_annotation`.
- `ui/screens/library.py` : `PageView` (page et surlignages, cadre tracé en mode « Surligner »), `AnnotationsPanel` (onglet Annotations : liste, note, « Voir dans la page », suppression confirmée). Icône `highlighter.svg`. ADR-023.

### État des tests
- ruff OK, pyright 0 erreur, pytest **536 réussis** ; captures vérifiées en clair et en sombre.

### En cours / interrompu
- Rien.

### Prochaine étape
- Lot D (recherche : FTS5, embeddings, rappel à 5), qui pourra aussi chercher dans les notes des annotations.

### Message pour Claude Code
- Les remplacements de texte contenant des antislashs, `\n` ou des accents passés par un script dans le shell Bash se sont encore abîmés : passer par l'outil d'édition pour ces lignes-là.
- Les tests d'interface ne montrent pas la fenêtre : attendre avec `isVisibleTo(parent)`, jamais `isVisible()`.
- `ruff --fix` retire un import pas encore utilisé : ajouter l'import en même temps que son premier usage.

### Message pour ChatGPT
- Rien pour l'instant.

### À vérifier par Ketan
- Lancer l'application (`uv run aerostudy`), ouvrir un vrai cours PDF, cliquer sur « Surligner », tracer un cadre sur un paragraphe et vérifier que le texte retrouvé dans l'onglet Annotations est le bon.

---

## Sessions précédentes (archive)

- 15/12/2026 — Claude Code — phase 2, lot C : écran Bibliothèque, documents récents, deux correctifs de sécurité de l'aperçu Markdown ; fusionné dans `main`, non poussé.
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
