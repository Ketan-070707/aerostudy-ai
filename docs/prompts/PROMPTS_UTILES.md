# Prompts utiles

Prompts courts à copier-coller selon la situation. Remplace ce qui est entre `< >`.

---

## 1. Reprendre le travail (début de chaque nouvelle session)

```
Reprends le projet AeroStudy AI. Suis le protocole de début de session de CLAUDE.md :
lis HANDOFF.md, PROJECT_STATE.md, TASKS.md et KNOWN_BUGS.md, vérifie git status et lance les tests.
Résume-moi en 5 lignes où on en est, puis propose le plan du prochain lot de la phase en cours
(prompt de phase : docs/prompts/<PHASE_X_...>.md). Attends ma validation avant de coder.
```

## 2. S'arrêter proprement (limite d'usage proche, ou fin de journée)

```
On s'arrête là pour cette session. Ne commence rien de nouveau.
Amène le code dans un état qui compile et passe les tests (ou annule le travail en cours s'il est trop instable),
puis fais le protocole de fin de session de CLAUDE.md : fichiers de collaboration, commits, rapport.
Dans HANDOFF.md, décris précisément où reprendre.
```

## 3. Signaler un bug

```
Bug : <ce qui se passe>
Étapes pour le reproduire : <1, 2, 3>
Résultat attendu : <…>
Capture ou message d'erreur : <coller ou glisser l'image>

Trouve la cause racine avant de corriger. Écris d'abord un test qui reproduit le bug et échoue,
puis corrige, vérifie que le test passe et qu'aucun autre test ne casse.
Ajoute l'entrée dans KNOWN_BUGS.md (statut corrigé, avec la cause) et fais le rapport.
```

## 4. Revue visuelle

```
Lance scripts/screenshots.py, ouvre toutes les captures de l'écran <nom de l'écran>
et compare-les à la maquette <numéro> de docs/design/.
Liste les écarts (alignements, espacements, tailles de texte, contrastes, textes coupés,
comportement en fenêtre étroite), classe-les par importance, corrige-les, puis refais les captures pour vérifier.
```

## 5. Audit de vérité (à faire de temps en temps)

```
Fais un audit de vérité : pour chaque élément marqué terminé dans PROJECT_STATE.md,
lance l'app et vérifie qu'il marche vraiment depuis l'interface. Cherche aussi les boutons sans action,
les chaînes en dur, les TODO sans tâche, les données fictives et les erreurs avalées.
Rétrograde ce qui n'est pas terminé, liste tout dans TASKS.md et KNOWN_BUGS.md, et fais le rapport.
Ne corrige rien avant que j'aie lu la liste.
```

## 6. Quand Claude Code part dans une mauvaise direction

```
Stop. Ce que tu fais ne correspond pas à ce que je veux : <explication>.
Reviens au dernier état stable (dis-moi lequel avant d'annuler quoi que ce soit),
relis <section de SPEC.md> et propose un nouveau plan court.
```

## 7. Test « comme un utilisateur » avec computer use

> Nécessite d'activer computer use dans les réglages de l'app Claude desktop.

```
Lance AeroStudy avec Demarrer_AeroStudy.bat. Parcours chaque écran de la barre latérale,
teste les actions principales de <écran>, passe en mode sombre puis clair, réduis la fenêtre à 1280×720.
Capture chaque problème visible et liste-les avec les étapes pour les reproduire.
```

---

## 8. Revue par ChatGPT (à coller dans ChatGPT)

Donne-lui le diff de la branche (`git diff main...<branche>`) ou, avec Codex, l'accès au dépôt.

```
Tu relis une branche du projet AeroStudy AI (application Windows Python/PySide6 de révision pour étudiants ingénieurs).
Les règles du projet sont dans CLAUDE.md et AGENTS.md, le cahier des charges dans docs/SPEC.md.

Relis le diff ci-dessous et signale, par ordre de gravité :
1. Bugs et erreurs de logique, cas limites non gérés.
2. Erreurs scientifiques (formules, unités, conventions de signe, valeurs de référence des tests).
3. Écarts avec SPEC.md et les règles d'or de CLAUDE.md (données fictives, citations, confidentialité, dépenses API).
4. Problèmes de sécurité (secrets, entrées non validées, contenu de document traité comme instruction).
5. Tests manquants.
6. Lisibilité et maintenabilité.
Pour chaque point : fichier, ligne, problème, correction proposée. Ne réécris pas tout le code.

<coller le diff>
```

## 9. Confier une tâche de développement à ChatGPT / Codex

```
Tu travailles sur le projet AeroStudy AI. Lis d'abord AGENTS.md puis CLAUDE.md : leurs règles s'appliquent.
Ta tâche : <T-0XX : description depuis TASKS.md>.
Périmètre : uniquement le module <module>, sur la branche codex/<sujet> créée depuis main à jour.
Références : docs/SPEC.md §<section>, docs/ARCHITECTURE.md.
Écris les tests d'abord (valeurs de référence de SPEC.md), puis le code, puis lance ruff, pyright et pytest.
À la fin : mets à jour TASKS.md, TEST_REPORT.md et HANDOFF.md (section « Message pour Claude Code »),
et fais le rapport de fin de session décrit dans CLAUDE.md. Ne fusionne pas dans main.
```

## 10. Faire relire le travail de ChatGPT par Claude Code avant fusion

```
ChatGPT a terminé la tâche <T-0XX> sur la branche codex/<sujet>. Lis son message dans HANDOFF.md,
relis le diff avec main, lance tous les tests et vérifie la cohérence avec ARCHITECTURE.md et SPEC.md.
Liste les problèmes trouvés. Ne fusionne pas : je déciderai après ta revue.
```
