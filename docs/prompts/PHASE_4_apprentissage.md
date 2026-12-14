# Phase 4 — Flashcards, fiches, exercices et mode partiel

> À coller dans Claude Code au début de la phase. **Un lot par session.**

---

On attaque la **phase 4** d'AeroStudy AI. Suis le protocole de début de session de `CLAUDE.md`. Références : `docs/SPEC.md` §8.10 à §8.13 et §8.16 ; maquette 5 (flashcards) ; moteurs de la phase 3.

Une branche par lot. Présente ton plan pour le lot et attends ma validation.

## Objectif

Je révise vraiment dans AeroStudy : cartes à répétition espacée, fiches exportables, exercices dont les corrigés sont calculés par les moteurs, et examens blancs inspirés de mes annales.

## Lot A — Flashcards (`flashcards`)

- FSRS avec la bibliothèque choisie en phase 0 ; paquets, types de cartes, révision au clavier (Espace, 1-4), statistiques, import et export CSV/TSV (`SPEC.md` §8.10).
- Génération depuis un document : le LLM propose, je valide ; chaque carte garde sa source.
- Écran conforme à la maquette 5 ; « Flashcards dues » sur la Vue d'ensemble.

## Lot B — Fiches (`revision`)

- Tous les types de `SPEC.md` §8.11, avec sources ; les exemples corrigés passent par les moteurs.
- Éditeur Markdown + LaTeX avec aperçu ; export PDF (rendu professionnel : titres, encadrés, tableaux, formules, pagination), Word et Markdown.
- Vérification : chaque page du PDF exporté rendue en image et regardée.

## Lot C — Exercices (`exams` ou `revision`, selon `ARCHITECTURE.md`)

- Modèles paramétrés par chapitre, solution calculée par les moteurs, graine reproductible, plages de paramètres physiquement valides.
- QCM et questions de cours générés depuis les documents, reliés à leur source et marqués « généré par IA, à vérifier ».
- Correcteur : numérique avec tolérance et unités, équivalence symbolique ; chaque modèle déclare ses erreurs classiques détectables (signe, unités, sinus et cosinus inversés…).
- Corrigé détaillé, barème et méthode pour chaque exercice ; mode guidé avec indices progressifs ; mode chronométré.
- Test obligatoire : pour chaque modèle, le corrigé repasse le correcteur et des réponses volontairement fausses sont refusées.

## Lot D — Mode partiel et khôlle en texte (`exams`)

- Import et analyse assistée des annales (je corrige les propositions dans un tableau) ; statistiques toujours accompagnées de « sur N annales ».
- Examen blanc de structure similaire, chronomètre, navigation, sauvegarde à chaque réponse, reprise après plantage, correction, note sur 20, analyse des erreurs, révisions ciblées proposées.
- **Aucune promesse de prédire le vrai sujet**, dans l'interface comme dans les textes.
- Khôlle en texte : questions une par une, relances, correction.

## Lot E — Profil pédagogique, première version (`revision`)

- Enregistrement de chaque tentative (exercice, carte, question d'examen) ; maîtrise par chapitre avec explication ; étiquettes d'erreurs.
- Exercices ciblés sur les erreurs fréquentes (exemple de `SPEC.md` §8.16 : sinus et cosinus dans les changements de repère).
- Widgets « Exercices en attente » et « Erreurs fréquentes » sur la Vue d'ensemble.

## Critères d'acceptation de la phase

- [ ] Ordonnancement FSRS déterministe et testé.
- [ ] Une fiche avec formules s'exporte en PDF propre (pages vérifiées visuellement).
- [ ] Aucun corrigé d'exercice numérique ne dépend uniquement du LLM.
- [ ] Un examen blanc interrompu reprend exactement où il en était.
- [ ] La maîtrise affichée s'explique par des réponses réelles.
- [ ] Captures comparées à la maquette 5.
