# Phase 1 — Socle : interface, données, installation

> À coller dans Claude Code au début de la phase. La phase demande plusieurs sessions : traite **un lot par session**, puis utilise le prompt de reprise (`PROMPTS_UTILES.md`).

---

On attaque la **phase 1** d'AeroStudy AI. Suis le protocole de début de session de `CLAUDE.md`. Références : `docs/SPEC.md` §7, §8.1, §8.2, §8.19, §8.21 ; `docs/design/README.md` ; maquettes du PDF de `docs/design/` ; décisions de `DECISIONS.md`.

Crée une branche par lot (`phase-1/<lot>`). Présente ton plan pour le lot et attends ma validation avant de coder.

## Objectif

À la fin de la phase, j'installe AeroStudy avec `Installer_AeroStudy.bat`, je le lance depuis le raccourci Bureau et j'obtiens une application **belle, fluide et honnête** : navigation, thèmes, langues, réglages, confidentialité, diagnostic et premier démarrage fonctionnent. Les modules métier arriveront dans les phases suivantes et n'apparaissent pas encore.

## Lot A — Fondations techniques

- `core` : chemins (`%APPDATA%\AeroStudy`, surcharge par `AEROSTUDY_DATA_DIR`), configuration typée et persistante, journalisation avec rotation et `crash.log` (exceptions Python et messages Qt), i18n JSON fr/en, service de tâches de fond (progression, annulation, erreurs remontées dans l'interface), bus d'événements simple.
- `database` : SQLAlchemy 2 en mode WAL, Alembic avec une première migration, sauvegarde automatique avant migration et sauvegardes régulières avec rotation, restauration.
- `app` : démarrage, assemblage des services, gestion propre de la fermeture.
- Tests : chemins, configuration, i18n (mêmes clés fr/en), migrations (base vide puis montée de version), sauvegarde et restauration, annulation d'une tâche.

## Lot B — Système de design et coque de l'application

- Jetons de design de `docs/design/README.md` → module de thème qui génère le QSS clair et sombre ; « suivre Windows » ; « Réduire les animations ».
- Police Inter et icônes Lucide embarquées, avec leurs fichiers de licence.
- Fenêtre principale qui mémorise son état ; **barre latérale rétractable** animée (maquettes), groupes de navigation de `SPEC.md` §7.1, mais **seuls les écrans existants apparaissent** ; carte profil en bas.
- En-tête d'écran avec titre, sous-titre et **badge d'état IA réel** (vérification asynchrone d'Ollama).
- Onglets de travail, toasts et centre de notifications, menus contextuels, palette Ctrl+K (écrans et réglages), registre de raccourcis modifiables (`SPEC.md` §7.3).
- Les composants (carte, carte KPI, badge, barre de progression, champ, bouton principal et secondaire, état vide) sont réutilisables et documentés.

## Lot C — Écrans du socle

- **Vue d'ensemble** minimale et honnête : salutation, date, état des services, actions réellement disponibles. Aucun chiffre tant qu'il n'y a pas de données.
- **Paramètres** : général, apparence, IA (modèle choisi parmi ceux installés, sans téléchargement pour l'instant), confidentialité, données et sauvegardes, raccourcis.
- **Confidentialité** : ce qui est stocké, où, quels traitements, ce qui peut sortir de la machine ; export ZIP de toutes les données ; suppression complète avec confirmation.
- **Diagnostic** minimal : RAM et CPU de l'app, taille du dossier de données, état d'Ollama et de Tesseract, versions.
- **Assistant de premier démarrage** : langue, thème, prénom, année et filière, détection d'Ollama et de Tesseract avec explications si absents.

## Lot D — Installation, outillage et vérification

- `installer/install.ps1`, `installer/uninstall.ps1` et les quatre `.bat` de `SPEC.md` §8.21 (même principe que Noor, que tu as inspecté en phase 0). La désinstallation **conserve les données** par défaut.
- Icône personnalisée (dessinée en SVG par le projet, convertie en `.ico` par un script) ; raccourcis Bureau et Menu Démarrer.
- `scripts/screenshots.py` : capture chaque écran en clair et en sombre, à 1280×800 et 1920×1080, dans `screenshots/`.
- Tests `pytest-qt` : navigation, repli de la barre latérale, changement de thème, palette Ctrl+K, réglages persistants, premier démarrage.
- Workflow GitHub Actions prêt (il tournera au premier push) ; en attendant, les mêmes commandes passent en local.
- Complète la section « Commandes » de `CLAUDE.md` avec les vraies commandes.

## Critères d'acceptation de la phase

- [ ] Installation complète depuis un dossier fraîchement cloné, puis lancement depuis le raccourci, sans console.
- [ ] Relancer l'installateur conserve les données ; désinstaller conserve les données sauf choix explicite.
- [ ] Thème clair et sombre conformes aux maquettes (captures comparées et commentées dans `TEST_REPORT.md`).
- [ ] Aucun bouton sans action, aucune chaîne en dur, aucun chiffre fictif.
- [ ] Badge IA juste quand Ollama est lancé, arrêté, ou sans modèle.
- [ ] Temps de démarrage et RAM au repos mesurés et notés.
- [ ] ruff, pyright et pytest passent ; résultats réels dans `TEST_REPORT.md`.

## Hors périmètre

Bibliothèque, assistant, moteurs, téléchargement de modèles : phases suivantes.

## Fin de chaque session

Protocole de fin de session de `CLAUDE.md`. Si le lot n'est pas fini, arrête-toi sur un état qui compile et passe les tests, et décris précisément la suite dans `HANDOFF.md`.
