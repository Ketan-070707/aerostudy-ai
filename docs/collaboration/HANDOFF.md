# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

- **Date** : 15/12/2026
- **Agent** : Claude Code (Opus 5.5)
- **Branche** : `phase-2/providers`, créée depuis `main` (non fusionnée, non poussée ; `main` contient les lots C, C2 et D, non poussé)
- **Phase / lot** : phase 2, lot E (T-044 à T-046)

### Ce qui a été fait
- `ai/providers/base.py` : interface `Provider` / `LocalProvider`, `ChatMessage`, `ChatOptions`, `Usage`, `ChatResult`, `Cancellation` (Stop depuis n'importe quel fil), `ProviderError` (avec le texte partiel).
- `ai/providers/ollama.py` : `OllamaProvider` adapté de Noor, en `http.client` : streaming, Stop par fermeture du socket, réflexion masquée, `think` seulement pour les modèles qui le déclarent, règles de l'ADR-008 vérifiées par `/api/ps` avant chaque réponse, téléchargement (`/api/pull`) avec progression.
- `ai/catalog.py` : modèles suggérés avec taille et licence relevées le 14/12/2026, espace libre.
- `Services.ollama` : arrêt des réponses puis libération de la mémoire à la fermeture.
- `ui/model_panel.py` : Paramètres > IA locale > « Tester et gérer les modèles » (tester, arrêter, télécharger après confirmation, libérer la mémoire).
- `tests/ai/fake_ollama.py` (faux serveur HTTP) et `tests/ai/fake_provider.py` ; `scripts/measure_chat.py`. ADR-025.

### État des tests
- ruff OK, pyright 0 erreur, pytest **619 réussis** ; captures vérifiées en clair et en sombre.

### En cours / interrompu
- Mesure de l'alternance avec Noor lancé (T-046) : il faut que Ketan lance Noor, puis `uv run python scripts/measure_chat.py --model qwen3.5:4b`.

### Prochaine étape
- Lot F : assistant de cours (conversation, citations vérifiées, hors corpus, document piégé, KaTeX, vue côte à côte), sur `Provider.chat` et `SearchIndex.search`.

### Message pour Claude Code
- Les remplacements de texte contenant des antislashs, `\n` ou des accents passés par un script dans le shell Bash se sont encore abîmés : passer par l'outil d'édition pour ces lignes-là.
- Les tests d'interface ne montrent pas la fenêtre : attendre avec `isVisibleTo(parent)`, jamais `isVisible()`.
- `ruff --fix` retire un import pas encore utilisé : ajouter l'import en même temps que son premier usage.
- Pour faire tourner un écran sans le vrai Ollama, remplacer `ui.services.ollama` par un `FakeProvider` (voir `tests/ui/test_model_panel.py`).

### Message pour ChatGPT
- Rien pour l'instant.

### À vérifier par Ketan
- Paramètres > IA locale : choisir `qwen3.5:4b`, cliquer sur « Tester le modèle », vérifier la réponse, essayer « Arrêter », puis « Libérer la mémoire ».
- Avec Noor lancé : refaire la mesure (T-046) et vérifier qu'AeroStudy ne décharge pas le modèle de Noor en se fermant.

---

## Sessions précédentes (archive)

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
