# Phase 7 — Performances, packaging, documentation et publication

> À coller dans Claude Code au début de la phase. **Un lot par session.**

---

On attaque la **phase 7** d'AeroStudy AI. Suis le protocole de début de session de `CLAUDE.md`. Références : `docs/SPEC.md` §8.20, §8.21, §9, §10, §6.

Une branche par lot. Présente ton plan pour le lot et attends ma validation.

## Lot A — Audit de vérité

- Relis `PROJECT_STATE.md` et `SPEC.md`. Pour chaque fonctionnalité marquée « terminée » : lance l'app, teste-la vraiment, et rétrograde tout ce qui ne marche pas complètement.
- Cherche les boutons sans action, les chaînes en dur, les `TODO` sans tâche, les données fictives qui traînent, les `except` qui avalent des erreurs.
- Liste tout dans `KNOWN_BUGS.md` et `TASKS.md`, puis corrige par ordre de gravité.

## Lot B — Performances mesurées

- Mesure sur ma machine : démarrage, RAM au repos, RAM avec modèle chargé, temps du premier token et durée moyenne de réponse, vitesse d'indexation, blocages du thread d'interface.
- Optimise les points faibles (chargement différé, cache, threads), puis remesure.
- `docs/PERFORMANCE.md` : méthode, configuration, date, résultats avant et après. Uniquement des chiffres mesurés.

## Lot C — Packaging Windows

- Version empaquetée PyInstaller en mode dossier (bibliothèques Qt remplaçables, conformément à la LGPL) ; installateur Windows si c'est stable.
- Test de mise à jour : installer la version précédente, créer des données, mettre à jour, vérifier que tout est conservé et que la migration s'est faite avec sauvegarde.
- Si possible, construction Windows dans GitHub Actions.

## Lot D — Documentation et dépôt public

- `README.md` (anglais) et `README.fr.md` : problème résolu, mon parcours d'étudiant (demande-moi ce que je veux y mettre), fonctionnalités **réelles**, captures **réelles** faites avec le corpus d'exemple (aucune donnée personnelle, aucun cours protégé), démonstration courte, installation, limites honnêtes.
- `docs/ARCHITECTURE.md` à jour avec schéma, documentation technique par module, guide utilisateur, `ROADMAP.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `docs/THIRD_PARTY_LICENSES.md` complet.
- Propose-moi la licence du projet avec ta justification (`SPEC.md` §6) et attends mon choix.
- Vérifie qu'aucun secret ni donnée personnelle n'est présent dans **tout l'historique Git**, pas seulement dans les fichiers actuels.

## Lot E — Publication (avec moi)

- Prépare la checklist de publication et le brouillon de la première release.
- **Ne pousse rien et ne publie rien sans mon accord explicite.**

## Critères d'acceptation de la phase

- [ ] Installation depuis le paquet sur une session Windows propre, puis mise à jour sans perte de données.
- [ ] Toutes les performances citées sont mesurées et datées.
- [ ] README avec captures réelles, limites honnêtes et aucune statistique inventée.
- [ ] Historique Git sans secret ni donnée personnelle.
