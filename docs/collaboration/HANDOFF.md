# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

- **Date** : 15/12/2026
- **Agent** : Claude Code (Opus 5.5)
- **Branche** : `phase-2/search`, construite sur `phase-2/pdf-annotations` (aucune des deux n'est fusionnée ni poussée ; `main` a le lot C fusionné, non poussé)
- **Phase / lot** : phase 2, lot D (T-056, T-063)

### Ce qui a été fait
- `rag/chunking.py` : passages d'environ 800 caractères par unité (page, diapositive, feuille, section), chevauchement de 120.
- Migration 0006 : `search_sources`, `search_chunks` (avec le titre de section), `search_vectors`, table FTS5 `search_fts` et ses déclencheurs.
- `ai/embeddings.py` : client Ollama `/api/embed`, local seulement ; `ai/local.py` : `is_local_url`.
- `rag/index.py` : `SearchIndex` (synchronisation incrémentale, BM25, cosinus NumPy, fusion RRF, tâche d'indexation qui n'échoue pas quand Ollama manque).
- `ui/search_controller.py` : relance l'indexation après import, OCR, restauration, changement de réglage ou retour d'Ollama ; recherches en tâche de fond, la dernière requête l'emporte.
- Bibliothèque : bascule « Documents | Dans le texte », passages avec extrait, ouverture à la bonne page ou section ; palette Ctrl+K : section « Dans tes cours ».
- `scripts/eval_rag.py` : mesure du rappel à 5 ; `bge-m3` suggéré (ADR-024). Note IA des Paramètres mise à jour.

### État des tests
- ruff OK, pyright 0 erreur, pytest **585 réussis** ; captures vérifiées en clair et en sombre.

### En cours / interrompu
- Rien.

### Prochaine étape
- Lot E : assistant avec citations (T-057 à T-060), qui s'appuie sur `SearchIndex.search`.

### Message pour Claude Code
- Les remplacements de texte contenant des antislashs, `\n` ou des accents passés par un script dans le shell Bash se sont encore abîmés : passer par l'outil d'édition pour ces lignes-là.
- Les tests d'interface ne montrent pas la fenêtre : attendre avec `isVisibleTo(parent)`, jamais `isVisible()`.
- `ruff --fix` retire un import pas encore utilisé : ajouter l'import en même temps que son premier usage.
- Un écran qui se rafraîchit à chaque `task_finished` se fait aussi réveiller par les recherches et les vérifications d'Ollama : filtrer sur les tâches qui changent vraiment les documents (`TEXT_TASKS`).

### Message pour ChatGPT
- Rien pour l'instant.

### À vérifier par Ketan
- Dans Paramètres > IA locale, choisir `bge-m3` comme modèle d'embeddings, attendre la fin de l'indexation (notification), puis chercher une question dans la Bibliothèque et vérifier que le passage ouvert est le bon.

---

## Sessions précédentes (archive)

- 15/12/2026 — Claude Code — phase 2, lot C2 : surlignage et annotations des PDF, texte des documents jamais lu comme du HTML ; branche `phase-2/pdf-annotations`, non fusionnée.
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
