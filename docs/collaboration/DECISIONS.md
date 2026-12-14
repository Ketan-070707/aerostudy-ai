# Décisions techniques

> Une entrée par décision importante. Ne jamais supprimer une entrée : si une décision change, en ajouter une nouvelle qui « remplace » l'ancienne.
> Format : contexte, décision, conséquences, statut (`proposée`, `acceptée`, `remplacée par ADR-xxx`).

---

## ADR-001 — Ordre des phases

- **Contexte** : le cahier des charges initial plaçait fiches, exercices et flashcards (phase 3) avant les moteurs scientifiques (phase 4). Or les exercices doivent avoir des corrigés calculés et vérifiés par des moteurs déterministes.
- **Décision** : ajouter une phase 0 (inspection et architecture) et placer les moteurs scientifiques en phase 3, avant l'apprentissage (phase 4). Ordre complet dans `SPEC.md` §11.
- **Conséquences** : les exercices de la phase 4 s'appuient directement sur des moteurs testés ; la phase 2 reste le cœur (bibliothèque + assistant).
- **Statut** : proposée — à confirmer par Ketan en phase 0.

## ADR-002 — Décisions techniques par défaut

- **Contexte** : `SPEC.md` §5 liste des choix par défaut (PySide6 Widgets, SQLite + SQLAlchemy + Alembic, FTS5 + embeddings locaux, KaTeX, FSRS, keyring, faster-whisper, etc.).
- **Décision** : à vérifier une par une en phase 0 (versions, Windows, Python 3.12, licences, poids), puis à consigner ici sous forme d'entrées séparées.
- **Statut** : proposée.

## ADR-003 — Réutilisation de Noor

- **Contexte** : Noor V4 (Python, PySide6) contient des composants éprouvés sur la machine de Ketan : gestion d'Ollama, stockage des clés, budget API, installation.
- **Décision** : s'en inspirer après inspection, adapter au besoin, citer l'origine ici. Ne pas reprendre l'index de fichiers par embeddings OpenAI (contraire à la confidentialité par défaut) ni l'algorithme de révision de type SM-2 (remplacé par FSRS). Ne jamais modifier le dépôt Noor.
- **Statut** : proposée — détails à compléter en phase 0.
