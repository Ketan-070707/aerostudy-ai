# Phase 2 — Bibliothèque, recherche et assistant IA avec citations

> À coller dans Claude Code au début de la phase. **Un lot par session**, puis prompt de reprise.

---

On attaque la **phase 2** d'AeroStudy AI : c'est le cœur de l'application. Suis le protocole de début de session de `CLAUDE.md`. Références : `docs/SPEC.md` §8.3, §8.4, §8.5 (partie phase 2), §8.19, §8.20 ; maquette 2 (assistant de cours) ; `DECISIONS.md`.

Une branche par lot (`phase-2/<lot>`). Présente ton plan pour le lot et attends ma validation.

## Objectif

J'importe mes cours (PDF, Word, PowerPoint, Excel, images, scans), je les retrouve, je les lis dans l'app, et je pose des questions à une IA **locale** qui répond à partir de mes cours avec des citations exactes (document + page) que je peux ouvrir d'un clic.

## Lot A — Corpus d'exemple et jeu d'évaluation (à faire en premier)

- Génère par script des cours **fictifs et libres de droits** dans `tests/fixtures/corpus/` : par exemple un CM de mécanique du solide (moment d'une force, torseurs), un TD avec corrigé, un cours d'aéro (ISA, portance), un PowerPoint, un tableur, un scan simulé (image d'une page), un document piégé contenant une instruction malveillante.
- `tests/fixtures/rag_eval.json` : une trentaine de questions avec le document et la page attendus, plus des questions hors corpus.
- Ce corpus servira aussi pour les captures et la démonstration GitHub.

## Lot B — Import et extraction (`documents`)

- Pipeline d'import en tâche de fond : vérification du type réel, copie de l'original, SHA-256, doublons, versions, extraction par unité de référence (page, diapo, feuille, section), tableaux, chapitres, repérage des zones mathématiques, OCR Tesseract si nécessaire (avec indice de confiance).
- Annulation, reprise après fermeture, indexation incrémentale.
- Sécurité de `SPEC.md` §8.3 (tailles, archives Office piégées, macros jamais exécutées).
- Tests sur tout le corpus d'exemple, y compris fichiers corrompus et vides.

## Lot C — Écran Bibliothèque

- Glisser-déposer de fichiers et de dossiers, progression visible, liste et grille, filtres (matière, type, chapitre, favoris), recherche.
- Métadonnées modifiables ; classement automatique **proposé** puis validé par l'utilisateur.
- Aperçu intégré (PDF, images, texte, Markdown ; texte extrait pour Office avec « Ouvrir dans l'application par défaut »).
- Annotations et surlignage sur les PDF (en base, jamais dans l'original), favoris, historique des versions.
- Documents récents sur la Vue d'ensemble.

## Lot D — Recherche (`rag`)

- Découpage qui respecte les limites de page, FTS5, embeddings via Ollama avec le modèle choisi en phase 0, index vectoriel, fusion des classements.
- Recherche intégrée à la palette Ctrl+K et à la Bibliothèque.
- Mesure du rappel à 5 sur `rag_eval.json`, notée dans `TEST_REPORT.md`.

## Lot E — Fournisseurs IA (`ai`)

- Interface `Provider`, `OllamaProvider` (en t'inspirant de `core/local.py` de Noor, inspecté en phase 0), `FakeProvider` pour les tests.
- Réglages IA : liste des modèles installés, téléchargement facultatif avec taille, progression et confirmation, libération de la RAM, threads, contexte, réflexion désactivée par défaut.
- Comptage des tokens et temps de réponse.

## Lot F — Assistant de cours

- Conversation en streaming, Stop (Échap) en moins d'une seconde, historique, choix de la portée, modes pédagogiques de `SPEC.md` §8.4.
- **Pipeline de citations vérifiées** exactement comme décrit dans `SPEC.md` §8.4 : passages numérotés, contrôle des marqueurs, document et page tirés des métadonnées, clic qui ouvre la bonne page.
- « Je n'ai pas trouvé ça dans tes cours » quand il le faut ; réponse de connaissances générales seulement étiquetée.
- Formules rendues avec KaTeX ; vue côte à côte document + conversation (maquette 2) ; « Expliquer la sélection ».
- Tests : citations valides et invalides, question hors corpus, document piégé, annulation, Ollama arrêté en cours de réponse.

## Critères d'acceptation de la phase

- [ ] J'importe un dossier de vrais cours sans que l'interface fige ; chaque passage connaît sa page.
- [ ] La question « Explique-moi comment calculer le moment d'une force » sur le corpus d'exemple donne une réponse avec formule en LaTeX, méthode, exemple numérique et citations cliquables exactes.
- [ ] Aucune citation inventée possible : démontré par un test.
- [ ] Rappel à 5 mesuré et noté ; temps du premier token et durée moyenne mesurés sur ma machine.
- [ ] RAM avec le modèle chargé mesurée et notée ; un seul modèle de discussion en mémoire.
- [ ] Captures vérifiées en clair et en sombre, comparées à la maquette 2.

## Hors périmètre

API payantes (phase 6), fiches et flashcards (phase 4), vérification par le solveur (phase 3).
