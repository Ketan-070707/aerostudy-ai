# Architecture d'AeroStudy AI

> État du 19 décembre 2026. La phase 7 vérifie le paquet Windows et prépare la publication.

## 1. Vue d'ensemble

Application de bureau Windows, mono-processus Python 3.13 (compatible 3.12), interface PySide6 Widgets. Le stockage principal se trouve dans `%APPDATA%\AeroStudy\` (ou `AEROSTUDY_DATA_DIR`). L'IA locale passe par Ollama (HTTP sur `localhost:11434`) ; les fournisseurs en ligne (phase 6) sont facultatifs et soumis à consentement.

## 2. Couches et modules

```mermaid
flowchart TB
    subgraph UI["Interface (ui)"]
        shell["Coque : fenêtre, barre latérale, onglets, palette Ctrl+K, toasts"]
        screens["Écrans : vue d'ensemble, bibliothèque, assistant, laboratoires, flashcards, planning, notes, réglages…"]
    end

    app["app : démarrage et assemblage des services"]

    subgraph SERVICES["Services métier"]
        documents["documents : import, extraction, OCR, aperçu"]
        rag["rag : découpage, embeddings, index, recherche hybride, citations"]
        ai["ai : fournisseurs, routage, budget, prompts"]
        learning["flashcards · revision · exams"]
        grades["grades"]
        voice["voice"]
        integrations["integrations : Moodle, Noor, Auriga, ICS"]
    end

    subgraph ENGINES["Moteurs déterministes (sans Qt, sans ai)"]
        math["mathematics"]
        aero["aeronautics"]
        meca["mechanics"]
        elec["electronics"]
    end

    subgraph FOUNDATION["Fondations"]
        core["core : chemins, config, i18n, journaux, tâches de fond, événements"]
        database["database : SQLAlchemy, Alembic, sauvegardes"]
        security["security : secrets, validation, fichiers dangereux"]
    end

    ollama[("Ollama (localhost)")]
    sqlite[("SQLite WAL + FTS5")]

    app --> UI
    app --> SERVICES
    UI --> SERVICES
    UI --> ENGINES
    SERVICES --> ENGINES
    SERVICES --> FOUNDATION
    ENGINES --> core
    UI --> core
    ai --> ollama
    database --> sqlite
```

## 3. Dépendances autorisées

Le sens est toujours **interface → services → moteurs et données**. Une flèche « A → B » signifie « A peut importer B ».

| Paquet | Peut importer | Ne doit jamais importer |
|---|---|---|
| `app` | tout | — |
| `ui` | services, moteurs, `core`, `database` (via les services de préférence) | — |
| `documents`, `rag`, `flashcards`, `revision`, `exams`, `grades`, `voice`, `integrations` | moteurs, `ai`, `core`, `database`, `security` | `ui`, Qt (sauf `QtCore` pour les signaux du service de tâches si nécessaire, décision à tracer) |
| `integrations` (en plus) | `documents` : un import venu de l'extérieur (Moodle) finit dans la bibliothèque (ADR-028) | — |
| `ai` | `core`, `database`, `security` | `ui`, Qt |
| `mathematics`, `aeronautics`, `mechanics`, `electronics` | `core` (erreurs, unités), NumPy, SciPy, SymPy, pint | `ui`, Qt, `ai`, `database`, tout autre service |
| `core`, `database`, `security` | bibliothèque standard et dépendances tierces | `ui`, services, moteurs |

Ces règles seront vérifiées par un test d'architecture (analyse des imports, tâche T-010) dès la phase 1.

Autres règles :
- Aucun traitement long dans le thread de l'interface : tout passe par le service de tâches de fond (progression, annulation, erreurs remontées).
- Imports lourds (SymPy, SciPy, OCR, voix, QtWebEngine) chargés à la demande, jamais au démarrage.
- Unités SI en interne ; conversion à l'affichage uniquement.

## 4. Flux principaux

### 4.1 Import → extraction → index → recherche → réponse citée (phase 2)

```mermaid
sequenceDiagram
    actor U as Ketan
    participant UI as ui (bibliothèque / assistant)
    participant T as core.tasks
    participant D as documents
    participant DB as database (SQLite)
    participant R as rag
    participant O as ai (Ollama)

    U->>UI: glisse un PDF
    UI->>T: tâche d'import (annulable)
    T->>D: vérifier le type réel, copier l'original, SHA-256
    D->>DB: document + métadonnées (doublon ?)
    D->>D: extraire texte et tableaux par page (OCR si besoin)
    D->>DB: passages (document, page)
    T->>R: indexer les nouveaux passages
    R->>DB: FTS5
    R->>O: embeddings (modèle choisi, ADR-009)
    R->>DB: vecteurs
    T-->>UI: progression, fin

    U->>UI: pose une question
    UI->>R: recherche hybride (FTS5 + vecteurs, fusion RRF)
    R->>DB: meilleurs passages
    R->>R: budget de contexte ≤ 4 096 jetons (ADR-008)
    R->>O: consignes + passages numérotés [1]…[n] (délimités comme données)
    O-->>UI: réponse en streaming (Stop / Échap)
    UI->>R: vérifier chaque citation [k]
    R-->>UI: citations valides → document et page tirés des métadonnées
```

Garanties : une citation inconnue est retirée et signalée ; le document et la page affichés viennent toujours de la base, jamais du texte du modèle ; une question hors corpus donne « Je n'ai pas trouvé ça dans tes cours ».

### 4.2 Moteur scientifique → corrigé d'exercice (phases 3 et 4)

```mermaid
flowchart LR
    tpl["Modèle d'exercice paramétré (exams/revision)"] -->|graine| params["Paramètres tirés dans des plages valides"]
    params --> engine["Moteur déterministe (mathematics / aeronautics / mechanics / electronics)"]
    engine --> sol["Solution exacte et/ou numérique, avec unités et étapes justifiées"]
    sol --> corr["Corrigé + barème + erreurs classiques détectables"]
    answer["Réponse de l'étudiant"] --> grader["Correcteur : tolérance + unités (pint), équivalence SymPy"]
    sol --> grader
    grader --> profile["Profil pédagogique (maîtrise, étiquettes d'erreurs)"]
    llm["LLM (facultatif)"] -.->|explique, ne calcule pas| corr
```

Règle d'or : le LLM explique, le moteur calcule. Un résultat n'est marqué « Vérifié » que si un moteur l'a recalculé.

## 5. Données

- Base SQLite unique (mode WAL), schéma versionné par Alembic ; sauvegarde automatique avant chaque migration et à intervalles réguliers, avec rotation.
- Copies intactes des documents importés, index, journaux et sauvegardes dans `%APPDATA%\AeroStudy\`.
- Environnement Python de l'utilisateur dans `%LOCALAPPDATA%\AeroStudy\venv\` (créé avec `py -3.13`).
- Les tests n'écrivent jamais dans le vrai dossier utilisateur : `AEROSTUDY_DATA_DIR` pointe vers `tmp_path` (fixture automatique de `tests/conftest.py`).

## 6. IA locale et cohabitation avec Noor

Voir `docs/collaboration/DECISIONS.md` ADR-008 : AeroStudy ne décharge jamais un modèle qu'il n'a pas chargé, ne raccourcit jamais un `keep_alive` en place, utilise les mêmes options que Noor (contexte 4 096, 4 threads) et limite le contexte RAG à 4 096 jetons.

## 7. Intégrations et stockage

- La base contient aussi les conversations, les fiches, les révisions FSRS, les tentatives et la progression. La migration 0013 ajoute les résultats d’entraînement. Les préférences, le planning et les budgets ont des fichiers locaux distincts.
- Les clés payantes restent dans le gestionnaire d’identifiants Windows. Le client prépare le corps JSON avant la demande de consentement. Le résumé pédagogique reste réservé au traitement local vérifié.
- Le serveur Noor vit pendant une activation explicite. Le thread HTTP transmet les actions d’interface par signal Qt. La recherche lexicale utilise l’index local. La création de fiche passe par le service de tâches. Voir [le contrat](integrations/noor.md).
- Dictée et lecture utilisent les périphériques Windows sur demande. Le travail de reconnaissance est exécuté hors de la boucle Qt. La khôlle ne réécrit pas le résultat de la copie.
- Les mesures du diagnostic sont agrégées en mémoire. Les écarts de battement Qt sont journalisés sans contenu de cours. Voir [la méthode](PERFORMANCE.md).
