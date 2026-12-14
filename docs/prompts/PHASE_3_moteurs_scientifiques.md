# Phase 3 — Moteurs scientifiques et laboratoires

> À coller dans Claude Code au début de la phase. **Un lot par session.** Le lot D (électronique) peut être confié à ChatGPT/Codex sur une branche `codex/electronics` (voir `AGENTS.md`).

---

On attaque la **phase 3** d'AeroStudy AI. Suis le protocole de début de session de `CLAUDE.md`. Références : `docs/SPEC.md` §8.6, §8.7, §8.8, §8.9 et leurs **tableaux de références** ; maquettes 3 (labo aéro) et 4 (labo mécanique).

Une branche par lot. Présente ton plan pour le lot et attends ma validation.

## Méthode imposée pour chaque moteur

1. **Tests d'abord** : écris les tests avec les valeurs de référence de `SPEC.md`, des cas limites (zéro, négatif, unités, singularités, entrées invalides) et quelques tests de propriétés (hypothesis). Vérifie qu'ils échouent.
2. **Moteur pur** : aucune dépendance à Qt ni à l'IA ; SI en interne ; hypothèses et domaine de validité déclarés dans le code ; erreurs explicites.
3. **Interface du laboratoire** : saisie, résultats avec unités, hypothèses affichées, graphiques interactifs (PyQtGraph), export PNG / CSV.
4. **Vérification** : tests verts, captures comparées aux maquettes, et contrôle croisé d'au moins trois références à la main ou avec un second outil, noté dans `TEST_REPORT.md`.

## Lot 0 — Briques communes

- Gestion des unités (saisie « 65 km/h », conversions, affichage) ; widget de graphique ; rendu LaTeX partagé ; widget de saisie d'expression avec aperçu.

## Lot A — Solveur mathématique (`mathematics`)

Tout le périmètre v1 de `SPEC.md` §8.6, dont le pivot de Gauss avec étapes en rationnels exacts, les intégrales doubles et curvilignes, et l'éditeur d'équations. Étapes affichées seulement quand le moteur sait les justifier.

## Lot B — Laboratoire aéronautique (`aeronautics`)

Tout le périmètre v1 de `SPEC.md` §8.7. Le point de vol de la maquette 3 doit redonner L ≈ 11,74 kN, D ≈ 1,47 kN, finesse 8,0. Bibliothèque d'avions : fictifs pour les exercices ; réels seulement avec une source citée pour chaque valeur. Bandeau « outil pédagogique, non certifié ».

## Lot C — Mécanique et RDM (`mechanics`)

Tout le périmètre v1 de `SPEC.md` §8.8 : torseurs, PFS, poutres isostatiques avec diagrammes N, T, M et conventions de signe, sections, contraintes, éditeur graphique de la maquette 4 (poser et déplacer, saisie au clavier, annuler et rétablir). Les cas hyperstatiques ou instables sont **détectés et refusés** avec une explication.

## Lot D — Électronique (`electronics`)

Tout le périmètre v1 de `SPEC.md` §8.9 : éditeur de circuit, MNA, Thévenin et Norton, phaseurs, Bode, transitoires, diodes et Zener à seuil, contrôles de cohérence du circuit.

## Lot E — Liens avec l'assistant

- Bouton « Vérifier avec le solveur » dans l'assistant ; le badge « Vérifié » n'apparaît que si le moteur a refait le calcul et trouvé le même résultat.
- Les laboratoires apparaissent dans la barre latérale (groupe « Laboratoires ») et dans Ctrl+K.

## Critères d'acceptation de la phase

- [ ] Toutes les références de `SPEC.md` §8.6 à §8.9 sont couvertes par des tests qui passent réellement.
- [ ] Changer un paramètre met à jour résultats et graphiques sans figer l'interface.
- [ ] Chaque résultat affiche ses unités et ses hypothèses.
- [ ] Aucun cas hors périmètre ne produit un résultat faux : il est refusé avec une explication.
- [ ] Captures comparées aux maquettes 3 et 4.

## Hors périmètre

Poutres hyperstatiques, transistors, génération d'exercices (phase 4).
