# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

- **Date** : 14/12/2026
- **Agent** : Claude Code (Opus 5.5)
- **Branche** : `main` (toutes les branches `phase-1/*` étaient déjà fusionnées)
- **Phase / lot** : publication d'une première version « en cours de développement » (T-109, en cours)

### Ce qui a été fait
- Contrôle de tout l'historique Git avant publication : aucun secret, `.env`, base, journal, cours protégé ni donnée personnelle ; 26 commits, tous avec l'adresse noreply GitHub de Ketan. Le PDF `docs/design/` (maquettes de Ketan, données fictives) est gardé.
- `README.md` (anglais) et `README.fr.md` réécrits : bandeau « Work in progress — phase 1 of 7 », ce qui marche vraiment, feuille de route 2 à 7 présentée comme prévue, lancement, méthode de travail.
- Trois captures réelles copiées dans `docs/screenshots/` (vue d'ensemble sombre, Paramètres clair, palette sombre).
- `LICENSE` (MIT, Ketan) existait déjà.

### État des tests
- ruff OK, pyright 0 erreur, pytest **282 réussis** en mode `offscreen` (Python 3.13). Un premier lancement sans `offscreen` a bloqué (B-001).

### En cours / interrompu
- Dépôt GitHub pas encore créé : `gh` n'est pas installé sur la machine. Ketan installe `gh` et se connecte, puis Claude Code crée `aerostudy-ai` (public) et pousse `main`.
- CI GitHub Actions jamais exécutée : à suivre au premier push.

### Prochaine étape
- Créer le dépôt, pousser `main`, suivre la CI (3.12 et 3.13) ; corriger sur `fix/ci` si besoin, après accord de Ketan.
- Puis lot C2 : écran Confidentialité (T-034), export et suppression des données (T-035), Diagnostic (T-036).

### Message pour Claude Code
- Lancer les tests avec `QT_QPA_PLATFORM=offscreen` et jamais en même temps que `scripts/screenshots.py` (B-001).
- Si l'interface change, regénérer les captures de `docs/screenshots/` pour que le README reste vrai.

### Message pour ChatGPT
- Rien pour l'instant.

### À vérifier par Ketan
- Relire `README.md` et `README.fr.md` avant le push (la capture de la vue d'ensemble montre un chemin temporaire contenant le nom d'utilisateur Windows `ketan`).

---

## Sessions précédentes (archive)

- 14/12/2026 — Claude Code — phase 1, lot C1 : Paramètres (six sections), assistant de premier démarrage, actions réelles de la vue d'ensemble, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot B2 : palette Ctrl+K, aide F1, notifications, registre de raccourcis, composants, onglets cachés, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot B1 : thème, fenêtre, barre latérale, badge IA réel, captures, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot A2 : base SQLite WAL, migrations Alembic, sauvegardes et restauration, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot A1 : noyau (chemins, réglages, journaux, i18n, tâches, événements, démarrage, test d'architecture), fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 0 : inspection, décisions ADR-001 à ADR-012, squelette, CI, backlog (sur `main`).
