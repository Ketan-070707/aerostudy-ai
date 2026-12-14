# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

- **Date** : 14/12/2026
- **Agent** : Claude Code (Opus 5.5)
- **Branche** : `phase-1/ui-shell` (créée depuis `main`, **non fusionnée**, non poussée)
- **Phase / lot** : phase 1, lot B1 — système de design et coque de l'application (terminé)

### Ce qui a été fait
- Téléchargements autorisés par Ketan : PySide6-Essentials 6.12.1 (+ shiboken6), pytest-qt 4.5.0, police Inter v4.1, 4 icônes Lucide 1.91.0, avec leurs licences.
- `ui/theme.py` : jetons → QSS clair / sombre / « suivre Windows », changement à chaud, « Réduire les animations », Inter chargée depuis le paquet, icônes Lucide recolorées.
- `ui/main_window.py`, `ui/sidebar.py`, `ui/components.py` (Card, StatusBadge, ScreenHeader, `set_tone`), `ui/screens/` (registre : seuls les écrans existants ; vue d'ensemble minimale).
- `ai/status.py` (`GET /api/tags`, ne charge aucun modèle) + `ui/ai_status.py` (vérification en tâche de fond toutes les 30 s) ; `ui/bridge.py` (événements du bus → signaux Qt).
- `app/gui.py` : point d'entrée (`uv run aerostudy`), messages Qt dans le journal (T-009 terminé), erreur de démarrage affichée dans une boîte de dialogue traduite.
- `scripts/screenshots.py` ; ADR-014 ; `CLAUDE.md` (commandes de lancement et de captures).
- T-009 et T-019 à T-025 terminés.

### État des tests
- ruff OK, pyright strict 0 erreur, pytest **219 réussis**, Python 3.13. Python 3.12 et la CI non exécutés.
- Captures vérifiées (16 PNG) et lancement natif sous Windows 11 vérifié ; mesures dans `TEST_REPORT.md` (Noor non lancé).

### En cours / interrompu
- Rien.

### Prochaine étape
- Ketan lance `uv run aerostudy`, relit et fusionne `phase-1/ui-shell`.
- Lot B2 : onglets de travail, toasts et centre de notifications, menus contextuels, palette Ctrl+K, registre de raccourcis modifiables. Puis C1 (Paramètres, Confidentialité, Diagnostic, premier démarrage).

### Message pour Claude Code
- Un nouvel écran = un `ScreenSpec` dans `ui/screens/__init__.py` ; la barre latérale et les captures le prennent automatiquement. Il doit fournir `header_texts()`.
- Aucune couleur dans les widgets : `objectName` ou propriété `tone` + règle dans `build_qss`. `test_style_sheet_uses_only_tokens` et `test_text_contrast_meets_wcag_aa` protègent le thème.
- Tests d'interface : fixtures `ui` / `make_ui` de `tests/ui/conftest.py` (faux Ollama). Pour un raccourci clavier, activer la fenêtre avec `windowHandle().requestActivate()` avant `QTest.keyClick`.
- Ne jamais passer de chemin absolu (`C:…`) dans `QT_QPA_PLATFORM` : Qt plante sans message.
- La carte profil affiche « Profil à compléter » : à relier à l'assistant de premier démarrage (lot C).

### Message pour ChatGPT
- Rien pour l'instant.

### À vérifier par Ketan
- Lancer `uv run aerostudy` et regarder la fenêtre (clair / sombre suit Windows, Ctrl+B).
- Relire et fusionner `phase-1/ui-shell`.
- Confirmer l'identité Git des commits (adresse noreply GitHub).

---

## Sessions précédentes (archive)

- 14/12/2026 — Claude Code — phase 1, lot A2 : base SQLite WAL, migrations Alembic, sauvegardes et restauration, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot A1 : noyau (chemins, réglages, journaux, i18n, tâches, événements, démarrage, test d'architecture), fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 0 : inspection, décisions ADR-001 à ADR-012, squelette, CI, backlog (sur `main`).
