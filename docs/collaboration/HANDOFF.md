# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

- **Date** : 14/12/2026
- **Agent** : Claude Code (Opus 5.5)
- **Branche** : `phase-1/privacy-diagnostics` (à jour avec `main`, **non fusionnée**, non poussée)
- **Phase / lot** : phase 1, lot C2 (T-034, T-035, T-036)

### Ce qui a été fait
- Paramètres > **Confidentialité** : ce qui est enregistré et où (chemin réel + « Ouvrir le dossier »), ce qui est traité, ce qui peut sortir ; alerte si l'adresse d'Ollama n'est pas locale.
- **Export ZIP** de toutes les données (`security/data_control.py`, sans Qt) : copie cohérente de la base, manifeste, fichier temporaire puis renommage ; refusé dans le dossier de données ; annulation sans reste.
- **Suppression complète** : mot « SUPPRIMER » à taper, l'application se ferme sans rien écrire, arrête ses services puis efface le dossier ; refuse tout dossier qui ne ressemble pas à celui d'AeroStudy ; message si des fichiers restent verrouillés.
- Paramètres > **Diagnostic** : mémoire et processeur réels (ctypes, sans psutil), tailles par catégorie mesurées en tâche de fond, services, versions ; rapport copiable sans secrets ni nom d'utilisateur (après la revue de sécurité automatique).
- Corrigés : B-002 (sauvegardes en un seul fichier), B-003 (fuite de widgets dans les tests, suite 85 s → 57 s). ADR-017.

### État des tests
- ruff OK, pyright 0 erreur, pytest **307 réussis** (deux passages). Captures : 48 PNG, Confidentialité et Diagnostic vérifiées en clair et sombre.

### En cours / interrompu
- Rien. La suppression n'a été exécutée que dans des dossiers de test, jamais sur le vrai `%APPDATA%\AeroStudy`.

### Prochaine étape
- Fusion de `phase-1/privacy-diagnostics` dans `main` si Ketan l'accepte, puis lot D (fin de la phase 1).
- Regénérer `docs/screenshots/` si on veut montrer les nouvelles sections dans le README.

### Message pour Claude Code
- Lancer les tests avec `QT_QPA_PLATFORM=offscreen` et jamais en même temps que `scripts/screenshots.py` (B-001).
- Dans les tests d'interface, toute fenêtre créée doit être libérée (voir `tests/ui/conftest.py`, B-003).

### Message pour ChatGPT
- Rien pour l'instant.

### À vérifier par Ketan
- Essayer à la main l'export (dans Documents) ; la suppression efface vraiment tout : à n'essayer qu'après un export.

---

## Sessions précédentes (archive)

- 14/12/2026 — Claude Code — `main` : publication sur GitHub (README, captures, CI corrigée et verte).
- 14/12/2026 — Claude Code — phase 1, lot C1 : Paramètres (six sections), assistant de premier démarrage, actions réelles de la vue d'ensemble, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot B2 : palette Ctrl+K, aide F1, notifications, registre de raccourcis, composants, onglets cachés, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot B1 : thème, fenêtre, barre latérale, badge IA réel, captures, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot A2 : base SQLite WAL, migrations Alembic, sauvegardes et restauration, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot A1 : noyau (chemins, réglages, journaux, i18n, tâches, événements, démarrage, test d'architecture), fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 0 : inspection, décisions ADR-001 à ADR-012, squelette, CI, backlog (sur `main`).
