# Phase 6 — API en ligne, voix et intégration Noor

> À coller dans Claude Code au début de la phase. **Un lot par session.** Tout ce qui est ici est facultatif pour l'utilisateur et désactivé par défaut.

---

On attaque la **phase 6** d'AeroStudy AI. Suis le protocole de début de session de `CLAUDE.md`. Références : `docs/SPEC.md` §8.5 (partie phase 6), §8.17, §8.18, §8.19 ; composants de Noor relevés en phase 0.

Une branche par lot. Présente ton plan pour le lot et attends ma validation.

## Règles spéciales de cette phase

- **Aucun appel réel à une API payante sans mon accord explicite**, donné dans la conversation, avec une estimation du coût avant l'appel. Les tests utilisent uniquement de faux fournisseurs.
- Aucun extrait de cours ne part vers une API sans fenêtre de consentement montrant exactement ce qui est envoyé.
- Le dépôt Noor n'est jamais modifié.

## Lot A — Fournisseurs en ligne (`ai`)

- `OpenAIProvider` et `AnthropicProvider` derrière l'interface `Provider` ; vérifie les SDK et les noms de modèles actuels avant de les écrire.
- Clés dans le Gestionnaire d'identifiants Windows (`keyring`), saisie masquée, bouton « Oublier la clé » qui vérifie la suppression.
- Suivi des tokens et des dépenses, budgets quotidien et mensuel avec blocage ferme, table de prix datée (un modèle inconnu est compté au tarif le plus cher), écran Dépenses.
- Routage : local par défaut ; API seulement sur demande ou selon des règles explicites et visibles.
- Badge d'en-tête « API en ligne (payante) active » quand c'est le cas.

## Lot B — Voix (`voice`)

- Reconnaissance locale faster-whisper : mesure la vitesse et la RAM de deux tailles de modèle sur ma machine et choisis avec moi.
- Synthèse par les voix Windows ; Piper seulement si sa licence est compatible (vérifiée en phase 0).
- Lecture des fiches, questions orales, interruption de la parole (inspire-toi de `bargein.py` de Noor), micro coupable instantanément et indicateur visible.
- Aucun enregistrement audio sur disque sauf choix explicite.

## Lot C — Khôlle orale (`exams`)

- Le mode khôlle de la phase 4, en version vocale : question, réponse orale transcrite, relances, correction et note indicative.

## Lot D — Interface locale pour Noor (`integrations`)

- API HTTP locale de `SPEC.md` §8.18, désactivée par défaut : `127.0.0.1` uniquement, jeton aléatoire, validation de toutes les entrées, notification dans AeroStudy pour toute action qui modifie des données.
- Tests : accès refusé sans jeton, entrées invalides, port déjà utilisé.
- `docs/integrations/noor.md` : description des points d'accès, exemples de requêtes et de réponses, exemple de client `httpx` à copier dans Noor par Ketan.

## Critères d'acceptation de la phase

- [ ] Sans clé ni activation, rien ne change et rien ne sort de la machine.
- [ ] Le budget bloque réellement au-delà de la limite (test).
- [ ] Le micro se coupe immédiatement et l'indicateur est fiable.
- [ ] L'API Noor refuse tout appel sans jeton ou depuis une autre adresse que 127.0.0.1.
