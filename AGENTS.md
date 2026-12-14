# AGENTS.md — consignes pour les agents (ChatGPT, Codex et autres)

Les règles du projet sont dans **`CLAUDE.md`**. Lis-le en entier : elles s'appliquent à tous les agents, pas seulement à Claude Code (règles d'or, architecture, conventions, Git, Définition de terminé, rapport de fin de session).

Le cahier des charges est dans `docs/SPEC.md`. L'état du projet est dans `docs/collaboration/`.

## Règles propres aux agents autres que Claude Code

1. **Une branche à toi** : travaille uniquement sur une branche `codex/<sujet>` créée depuis `main` à jour. Ne fusionne jamais dans `main` toi-même : l'utilisateur fusionne après relecture.
2. **Une tâche à la fois** : prends une tâche de `docs/collaboration/TASKS.md` assignée à « ChatGPT ». Passe-la en « en cours (ChatGPT) » avant de commencer.
3. **Reste dans ton périmètre** : ne modifie que les fichiers liés à cette tâche. Si tu dois toucher un module partagé (`core`, `database`, `ui/theme`), écris-le d'abord dans `HANDOFF.md` et demande l'accord de l'utilisateur.
4. **Avant de coder** : lis `HANDOFF.md` (surtout « Message pour ChatGPT ») et `DECISIONS.md`. Ne remets pas en cause une décision déjà prise sans proposer une nouvelle entrée dans `DECISIONS.md`.
5. **À la fin** : mêmes vérifications et même rapport que dans `CLAUDE.md`, puis mets à jour les fichiers de collaboration et écris dans `HANDOFF.md`, section « Message pour Claude Code », ce que tu as fait, les fichiers modifiés et ce qui reste à vérifier.

## Rôle conseillé pour ChatGPT

- **Relecteur** : relire une branche ou un diff et signaler bugs, cas limites oubliés, tests manquants, incohérences avec `SPEC.md`. Voir `docs/prompts/PROMPTS_UTILES.md`, « Revue par ChatGPT ».
- **Développeur d'appoint** : prendre un module isolé (par exemple `electronics/` ou `grades/`) sur sa propre branche, jamais en même temps que Claude Code sur les mêmes fichiers.
- **Second avis** : vérifier indépendamment des formules physiques et des valeurs de référence utilisées dans les tests.
