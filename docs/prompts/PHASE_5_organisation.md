# Phase 5 — Notes, planning et tableau de bord complet

> À coller dans Claude Code au début de la phase. **Un lot par session.** Le lot A (notes) peut être confié à ChatGPT/Codex sur une branche `codex/grades`.

---

On attaque la **phase 5** d'AeroStudy AI. Suis le protocole de début de session de `CLAUDE.md`. Références : `docs/SPEC.md` §8.2, §8.14, §8.15, §8.16 ; maquettes 1 (tableau de bord) et 6 (planning) ; ce que tu as relevé en phase 0 sur `moyennes-auriga-ipsa`.

Une branche par lot. Présente ton plan pour le lot et attends ma validation.

## Objectif

Je pilote mon semestre : mes notes et moyennes justes, un planning de révision réaliste qui se recalcule, et un tableau de bord qui reflète vraiment où j'en suis.

## Lot A — Notes et moyennes (`grades`)

- Modèle de règles configurable (UE, ECTS, matières et poids, types d'épreuves et poids), exportable et importable en JSON.
- Préréglage « IPSA Aéro 2 – S1 – 2026-2027 » porté depuis le script `moyennes-auriga-ipsa` (lecture seule : clone-le dans un dossier temporaire), source citée, étiqueté « indicatif ».
- **Non-régression** : génère une fois avec Node des fixtures JSON à partir de la fonction `calculer` du script (elle est exportée), et vérifie que le Python donne les mêmes moyennes. Référence : Ma211 avec Partiel 12 et DS 15 → 13,20.
- Saisie manuelle, import CSV et Excel avec correspondance de colonnes, moyennes provisoires, simulation, note nécessaire pour un objectif, historique et graphiques, absences.
- Import Auriga **uniquement par fichier** (CSV, ou JSON exporté par le script). Rédige dans `docs/integrations/auriga.md` la modification proposée pour ajouter un bouton « Exporter pour AeroStudy » au script, **sans toucher à son dépôt**.
- Aucune règle de validation IPSA inventée (compensation, éliminatoires, rattrapages) : configurable seulement, et dit clairement.

## Lot B — Planning (`revision`)

- Moteur de planification déterministe et explicable de `SPEC.md` §8.15 ; tests avec entrées fixes (disponibilités respectées, aucun chevauchement, résultat identique à chaque exécution).
- Import ICS des obligations ; calendrier hebdomadaire modifiable (maquette 6) ; replanification d'une session manquée avec résumé des changements.
- Pomodoro, mode concentration, rappels locaux (notifications Windows, icône dans la zone de notification), historique des sessions.

## Lot C — Profil complet et tableau de bord final

- Maîtrise, temps par matière, progression, recommandations avec leur « pourquoi ».
- Vue d'ensemble complète selon la maquette 1 et le tableau de `SPEC.md` §8.2 : chaque widget alimenté par de vraies données, état vide utile sinon.
- Recherche Ctrl+K étendue à tous les contenus.

## Critères d'acceptation de la phase

- [ ] Les moyennes Python et JavaScript sont identiques sur les fixtures.
- [ ] Le planning respecte les créneaux, les événements ICS et les dates de partiels, et se recalcule après une session manquée.
- [ ] Toutes les recommandations sont explicables.
- [ ] Le tableau de bord n'affiche aucun chiffre qui ne vient pas de mes données.
- [ ] Captures comparées aux maquettes 1 et 6.
