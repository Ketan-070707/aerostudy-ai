# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

- **Date** : 14/12/2026
- **Agent** : Claude Code (Opus 5.5)
- **Branche** : `phase-1/settings` (créée depuis `main`, **non fusionnée**, non poussée)
- **Phase / lot** : phase 1, lot C1 — Paramètres, premier démarrage, vue d'ensemble (T-031, T-032, T-033 terminés ; T-029 terminé)

### Ce qui a été fait
- `ui/settings_controller.py` : seul point d'entrée pour modifier les réglages (vérification, enregistrement immédiat, application à chaud sauf la langue) ; signaux `changed`, `failed`, `shortcuts_changed` ; `bound_actions` (raccourcis qui ont une cible).
- `ui/screens/settings.py` : écran Paramètres, en bas de la barre latérale, Ctrl+, ; six sections ; réinitialisation par section avec confirmation ; sauvegarde et restauration en tâche de fond ; modification des raccourcis (conflits refusés).
- `ui/first_run.py` : assistant affiché une fois avant la fenêtre (`app/gui.py: start_interface`) ; langue appliquée tout de suite ; Ollama et Tesseract seulement détectés.
- `documents/tesseract.py` : recherche de `tesseract.exe` (PATH et dossiers habituels), sans rien lancer.
- Vue d'ensemble : carte « Actions disponibles » (profil, modèle, sauvegardes, palette), boutons affichés seulement s'ils servent.
- Palette : « Aller à : Paramètres » et une commande par section ; les thèmes choisis dans la palette sont maintenant gardés.
- Style des listes déroulantes, compteurs, cases à cocher, listes ; deux chevrons SVG dessinés pour le projet (`assets/ui/`).
- ADR-016.

### État des tests
- ruff OK, pyright strict 0 erreur, pytest **282 réussis** (deux passages), Python 3.13. Python 3.12 et la CI non exécutés.
- 46 captures vérifiées ; défauts corrigés (détail dans `TEST_REPORT.md`).
- Lancement natif sur un dossier neuf : pas d'erreur en 12 s, mais l'assistant n'a pas été regardé à l'écran.

### En cours / interrompu
- Rien d'interrompu.

### Prochaine étape
- Ketan essaie l'assistant et les Paramètres, puis fusionne `phase-1/settings`.
- Lot C2 : écran Confidentialité complet (T-034), export ZIP et suppression des données (T-035), Diagnostic (T-036).

### Message pour Claude Code
- Modifier un réglage depuis l'interface = `ctx.settings.update_section(section, **values)` ; jamais `services.config.update` directement depuis un écran.
- Un écran qui affiche des réglages se met à jour sur `ctx.settings.changed`.
- Pour tester une confirmation : remplacer `screen.confirm` (aucune boîte de dialogue dans les tests).
- Pour revoir l'assistant : un `AEROSTUDY_DATA_DIR` neuf, ou `general.first_run_done` à `false` dans `settings.json`.

### Message pour ChatGPT
- Rien pour l'instant.

### À vérifier par Ketan
- Essayer l'assistant sur un dossier neuf, puis les Paramètres ; changer un raccourci ; faire une sauvegarde puis une restauration.
- Fusionner `phase-1/settings`.
- Confirmer l'identité Git des commits (adresse noreply GitHub).

---

## Sessions précédentes (archive)

- 14/12/2026 — Claude Code — phase 1, lot B2 : palette Ctrl+K, aide F1, notifications, registre de raccourcis, composants, onglets cachés, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot B1 : thème, fenêtre, barre latérale, badge IA réel, captures, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot A2 : base SQLite WAL, migrations Alembic, sauvegardes et restauration, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot A1 : noyau (chemins, réglages, journaux, i18n, tâches, événements, démarrage, test d'architecture), fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 0 : inspection, décisions ADR-001 à ADR-012, squelette, CI, backlog (sur `main`).
