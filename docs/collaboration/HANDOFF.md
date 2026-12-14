# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

- **Date** : 14/12/2026
- **Agent** : Claude Code (Opus 5.5)
- **Branche** : `phase-1/ui-b2` (créée depuis `main`, **non fusionnée**, non poussée)
- **Phase / lot** : phase 1, lot B2 — onglets, notifications, palette, raccourcis, composants (terminé, avec deux restes planifiés)

### Ce qui a été fait
- Choix de Ketan : onglets prêts mais **cachés** jusqu'à la phase 2 ; galerie des composants **réservée au développement** (ADR-015).
- 8 icônes Lucide de plus, autorisées par Ketan (bell, x, search, keyboard, inbox, sun, moon, monitor).
- `core/shortcuts.py` : registre de toutes les actions de §7.3, `shortcuts.json`, conflits refusés (même avec les actions réservées).
- `ui/notifications.py` : toasts (empilés, se ferment seuls, restent au survol, clic droit « Copier le message ») et centre de notifications (cloche + compteur dans l'en-tête), alimentés par les tâches échouées, les avertissements de démarrage et les changements d'état de l'IA.
- `ui/palette.py` : palette Ctrl+K (écrans et commandes réelles, sans accents ni casse) et aide F1 (raccourcis branchés seulement).
- `ui/tabs.py` (caché), `ui/gallery.py` (développement), composants ajoutés dans `ui/components.py` (carte KPI, barre de progression, boutons, champ, état vide, menus).
- `scripts/screenshots.py` capture aussi palette, aide, panneau, galerie, menu, toast.

### État des tests
- ruff OK, pyright strict 0 erreur, pytest **260 réussis** (deux passages), Python 3.13. Python 3.12 et la CI non exécutés.
- 32 captures vérifiées ; 6 défauts visuels trouvés et corrigés (détail dans `TEST_REPORT.md`).

### En cours / interrompu
- T-026 : afficher les onglets et brancher Ctrl+T / Ctrl+W en phase 2 (bibliothèque).
- T-029 : écran de modification des raccourcis au lot C1 (`ShortcutRegistry.set` puis `MainWindow.bind_shortcuts()`).

### Prochaine étape
- Ketan relit et fusionne `phase-1/ui-b2`.
- Lot C1 : écrans Paramètres (dont raccourcis et réglages dans la palette), Confidentialité, Diagnostic, assistant de premier démarrage (qui remplira la carte profil).

### Message pour Claude Code
- Une commande de palette = un `Command` dans `MainWindow.commands()` ; une action de raccourci = une entrée de `MainWindow.handlers()` (l'ID doit exister dans `core.shortcuts.ACTIONS`).
- Notifier = `window.notifications.notify(level, title, message)` depuis le thread de l'interface ; depuis un thread de travail, passer par le bus d'événements et `ui/bridge.py`.
- Un bouton sans action : `primary_button(text)` sans callback le désactive. Ne jamais créer de bouton actif qui ne fait rien.
- Les fenêtres surgissantes (palette, aide, panneau, menus) sont des fenêtres à part : les captures les prennent séparément.

### Message pour ChatGPT
- Rien pour l'instant.

### À vérifier par Ketan
- Lancer `uv run aerostudy`, essayer Ctrl+K, F1, la cloche ; couper Ollama pour voir le toast « L'IA locale ne répond plus » (sous 30 s).
- Relire et fusionner `phase-1/ui-b2`.
- Confirmer l'identité Git des commits (adresse noreply GitHub).

---

## Sessions précédentes (archive)

- 14/12/2026 — Claude Code — phase 1, lot B1 : thème, fenêtre, barre latérale, badge IA réel, captures, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot A2 : base SQLite WAL, migrations Alembic, sauvegardes et restauration, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot A1 : noyau (chemins, réglages, journaux, i18n, tâches, événements, démarrage, test d'architecture), fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 0 : inspection, décisions ADR-001 à ADR-012, squelette, CI, backlog (sur `main`).
