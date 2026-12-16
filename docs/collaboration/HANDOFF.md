# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

- **Date** : 15/12/2026
- **Agent** : Claude Code (Opus 5.5)
- **Branche** : `main` (16/12/2026) : lots C à F, KaTeX (T-061), Moodle (T-114) et correctifs fusionnés, **non poussé** (≈ 36 commits d'avance sur `origin/main`). Règle de Ketan : dès qu'une branche passe (pytest, ruff, pyright), la fusionner dans `main` sans demander ; ne jamais pousser sans sa demande.
- **Phase / lot** : phase 2, lot F (T-057 à T-062)

### Ce qui a été fait
- `rag/prompting.py` : consignes, neuf modes, budget de la fenêtre de contexte, passages délimités et neutralisés, vérification des citations (numéros inconnus retirés avec l'espace qui les précède, marqueur `[HORS COURS]`).
- `rag/assistant.py` : conversations (migration 0007), portée, passages pertinents (mots-clés ou similarité au-dessus d'un seuil mesuré par modèle : `bge-m3` 0,45), réponse en streaming, arrêt qui garde le texte partiel, erreur qui garde la question.
- `ui/screens/assistant.py` : écran Assistant (page du cours à gauche, conversation à droite, pastilles de source, « Expliquer une zone », Arrêter et Échap, historique, portée, mode). Quatre icônes dessinées pour le projet (message-square, send, square, plus).
- `scripts/eval_rag.py` donne la meilleure similarité des questions dans et hors des cours ; `scripts/eval_assistant.py` essaie l'assistant avec les vrais modèles sur le corpus fictif. ADR-026.

### État des tests
- Suite complète (`$env:QT_QPA_PLATFORM='offscreen'; uv run pytest -q`) : **649 réussis, 2 échoués** (tests de la palette qui ne connaissaient pas encore l'écran Assistant ni Échap) ; attentes mises à jour, `tests/ui/test_palette.py` relancé : 7 réussis. ruff OK, format OK, pyright 0 erreur. Captures assistant vérifiées en clair et en sombre (réponse scriptée). Mesure réelle de l'assistant faite (Noor arrêté) : page attendue citée 37/37, aucune référence inventée, piège sans effet, 3/6 hors cours arrêtées avant le modèle, 40,5 s par réponse dont 31,5 s avant le premier mot. **T-112 fait ensuite** : 3 passages + rappel de citation → 37/37, 4/6 hors cours, premier mot 18,0 s, réponse 27,6 s ; suite complète après ce changement : **651 réussis**, ruff, format et pyright propres.

### En cours / interrompu
- Moodle (T-114) : **fait** sur `phase-2/moodle` (qui contient aussi `phase-2/katex`), 707 tests verts, ADR-028 ; **fusionné dans `main`** avec les correctifs de sécurité (`fix/moodle-key`) ; 710 tests verts ; reste l'essai par Ketan sur le vrai Moodle (bouton « Moodle » de la Bibliothèque).
- KaTeX (T-061) : **fait** sur `phase-2/katex` (téléchargement accepté par Ketan) ; 666 tests verts ; RAM ≈ +270 Mo à la première formule ; captures des formules avec `scripts/screenshots.py --native`. **Fusionné dans `main`.**
- Mesure de l'alternance avec Noor lancé (T-046), toujours à faire.

### Prochaine étape
- Essai de l'assistant par Ketan sur ses vrais cours ; puis KaTeX si Ketan accepte le téléchargement, ou la phase 3 (moteurs de calcul).

### Message pour Claude Code

**16/12/2026 — T-113** · rag/assistant.py, tests/rag/test_assistant.py et scripts/eval_assistant.py. Filtre bge-m3 après restriction au périmètre. À valider sur de vrais cours, surtout les paraphrases.


**16/12/2026 — T-116** · B-004 corrigé dans database/backups.py via Path.resolve().as_uri(). Test de restauration ajouté dans tests/database/test_backups.py.

- B-004 : accord de Ketan reçu pour database/backups.py et tests de régression.
- Les remplacements contenant des antislashs passés par un script Python dans le shell Bash s'abîment : utiliser l'outil d'édition.
- Avec un modèle d'embeddings, la recherche renvoie toujours des passages : le « pas trouvé » dépend du seuil de `rag/assistant.py` (`MIN_SIMILARITY`), à mesurer pour tout nouveau modèle avec `scripts/eval_rag.py`.
- Un écran construit avant l'import ne voit pas les documents : l'écran Assistant se rafraîchit à la fin des tâches d'import (`TEXT_TASKS`).
- Les icônes d'un écran doivent être redessinées au changement de thème (`IconSet.apply`), sinon elles disparaissent en thème clair.

### Message pour ChatGPT
- **Codex reprend le projet** : lire d'abord `docs/collaboration/CODEX_BRIEF.md` (passation complète : règles de Ketan, état Git, ce qui est fait, ce qui reste dans l'ordre, méthode, pièges). La mesure réelle de l'assistant est faite (voir `TEST_REPORT.md`) ; T-112 est fait ; prochaines étapes : section 6.1 du brief (question de la phase dans l'appli, rapport, demander la fusion), puis T-113.

### À vérifier par Ketan
- Écran Assistant avec `qwen3.5:4b` : poser une question sur un vrai cours, cliquer sur une source, essayer « Arrêter » et Échap, « Expliquer une zone », et une question sans rapport avec les cours.

---

## Sessions précédentes (archive)

- 15/12/2026 — Claude Code — phase 2, lot E : fournisseurs IA (interface Provider, Ollama local avec Stop et cohabitation avec Noor, test, téléchargement confirmé et libération de la mémoire dans les Paramètres) ; fusionné dans `main`, non poussé.
- 15/12/2026 — Claude Code — phase 2, lot D : recherche dans le texte des cours (FTS5, embeddings locaux, fusion RRF, Bibliothèque et Ctrl+K), `bge-m3` suggéré ; fusionné dans `main` avec le lot C2, non poussé.
- 15/12/2026 — Claude Code — phase 2, lot C2 : surlignage et annotations des PDF, texte des documents jamais lu comme du HTML ; fusionné dans `main` avec le lot D, non poussé.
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
