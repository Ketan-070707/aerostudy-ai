# Décisions techniques

> Une entrée par décision importante. Ne jamais supprimer une entrée : si une décision change, en ajouter une nouvelle qui « remplace » l'ancienne.
> Format : contexte, décision, conséquences, statut (`proposée`, `acceptée`, `remplacée par ADR-xxx`).

---

## ADR-001 — Ordre des phases

- **Contexte** : le cahier des charges initial plaçait fiches, exercices et flashcards (phase 3) avant les moteurs scientifiques (phase 4). Or les exercices doivent avoir des corrigés calculés et vérifiés par des moteurs déterministes.
- **Décision** : ajouter une phase 0 (inspection et architecture) et placer les moteurs scientifiques en phase 3, avant l'apprentissage (phase 4). Ordre complet dans `SPEC.md` §11.
- **Conséquences** : les exercices de la phase 4 s'appuient directement sur des moteurs testés ; la phase 2 reste le cœur (bibliothèque + assistant).
- **Statut** : acceptée (Ketan, phase 0, 14/12/2026).

## ADR-002 — Décisions techniques par défaut

- **Contexte** : `SPEC.md` §5 liste des choix par défaut (PySide6 Widgets, SQLite + SQLAlchemy + Alembic, FTS5 + embeddings locaux, KaTeX, FSRS, keyring, faster-whisper, etc.).
- **Décision** : vérifiés un par un en phase 0 le 14/12/2026 (PyPI, npm, registre Ollama, essais locaux). Les choix confirmés sans changement restent ceux de `SPEC.md` §5 ; les choix modifiés ou précisés ont leur propre entrée (ADR-004 à ADR-012). Versions et licences : `docs/THIRD_PARTY_LICENSES.md`.
- **Statut** : acceptée (Ketan, phase 0).

## ADR-003 — Réutilisation de Noor

- **Contexte** : Noor V4 (Python, PySide6) contient des composants éprouvés sur la machine de Ketan : gestion d'Ollama, stockage des clés, budget API, installation.
- **Décision** : s'en inspirer après inspection, adapter au besoin, citer l'origine ici. Ne pas reprendre l'index de fichiers par embeddings OpenAI (contraire à la confidentialité par défaut) ni l'algorithme de révision de type SM-2 (remplacé par FSRS). Ne jamais modifier le dépôt Noor. Détail des composants et de leurs adaptations : ADR-006.
- **Statut** : acceptée (Ketan, phase 0).

## ADR-004 — Python 3.13, compatible 3.12

- **Contexte** : `SPEC.md` prévoyait Python 3.12. L'inspection du 14/12/2026 montre que 3.12 n'est pas installé sur la machine, alors que 3.13.17 l'est (et sert déjà au venv de Noor). Toutes les dépendances prévues publient des wheels Windows compatibles 3.13 (PySide6 6.12 en abi3, NumPy 2.5, SciPy 1.18, ctranslate2 4.9, faiss-cpu 1.16, onnxruntime 1.32…). Seul RapidOCR (alternative non retenue) exige `<3.13`.
- **Décision** : Python **3.13** pour le développement et l'installation ; `requires-python = ">=3.12,<3.14"` ; la CI tourne sur 3.12 **et** 3.13. L'installateur cible explicitement `py -3.13`, **jamais** le Python par défaut.
- **Conséquences** : rien à installer ; il ne faut utiliser aucune syntaxe propre à 3.13 tant que 3.12 est supporté (la CI le vérifie). `CLAUDE.md` et `SPEC.md` mis à jour.
- **Statut** : acceptée (Ketan, phase 0).

## ADR-005 — Licence du projet : MIT

- **Contexte** : le dépôt sera public. Aucune dépendance (A)GPL n'est retenue : PyMuPDF (AGPL) est écarté au profit de pypdfium2 + pdfplumber (ADR-007), Piper (GPL) ne serait qu'un programme externe (ADR-011). Qt est sous LGPL-3.0, utilisé en liaison dynamique.
- **Décision** : licence **MIT** (fichier `LICENSE`). Le paquet PyInstaller sera en mode dossier pour garder les bibliothèques Qt remplaçables (obligation LGPL).
- **Conséquences** : toute nouvelle dépendance (A)GPL est refusée sauf nouvelle décision. `docs/THIRD_PARTY_LICENSES.md` tenu à jour.
- **Statut** : acceptée (Ketan, phase 0).

## ADR-006 — Code repris de Noor sous licence MIT

- **Contexte** : le dépôt `Ketan-070707/noor-local` n'a pas de fichier de licence. Ketan en est l'auteur.
- **Décision** : Ketan **autorise la reprise de son code de Noor sous licence MIT** dans AeroStudy (accord donné en phase 0, le 14/12/2026). Fichiers d'origine concernés (commit `dd47915`, version 4.0.0-alpha.19) :

  | Fichier d'origine (Noor) | Destination prévue (AeroStudy) | Phase | Adaptations |
  |---|---|---|---|
  | `noor/core/local.py` | `ai/providers/ollama.py` | 2 | Typage, i18n, interface `Provider`, embeddings (`/api/embed`), règles de cohabitation (ADR-008). Supprimer `online()` (contacte api.openai.com) et le routage / les consignes propres à Noor. |
  | `tests/test_local.py` (classe `FakeOllama` et son serveur HTTP) | `tests/ai/fake_ollama.py` | 2 | Passage à pytest (fixture), ajout de `/api/embed`. |
  | `noor/system/paths.py` | `core/paths.py` | 1 | `AEROSTUDY_DATA_DIR`, chemin du venv dans `%LOCALAPPDATA%`. |
  | `installer/install.ps1`, `installer/uninstall.ps1` | `installer/` | 1 | `py -3.13` explicite, dépendances figées, vérification Ollama / Tesseract + `fra`, journal dans `%LOCALAPPDATA%`, demander avant de fermer l'app ouverte, retirer vosk et winrt. |
  | `noor/core/credentials.py` | `security/secrets.py` | 6 | Service `AeroStudy`, un compte par fournisseur, `AeroStudyError`. |
  | `noor/core/costs.py`, `assets/pricing.json` | `ai/budget.py`, `assets/pricing.json` | 6 | Budget quotidien bloquant, table datée avec Anthropic, prix revérifiés, découplage du stockage de Noor. |
  | `tests/fake_openai.py` | `tests/ai/fake_openai.py` | 6 | Adapter à l'API utilisée alors ; version Anthropic. |
  | `noor/core/bargein.py` | `voice/bargein.py` | 6 | Brancher sur la synthèse locale. |

- **Non repris** : `noor/core/fileindex.py` (embeddings OpenAI), `noor/core/study.py` (type SM-2).
- **Conséquences** : chaque fichier repris porte en tête un commentaire « Adapted from noor-local (<fichier>), MIT, same author ». Le dépôt Noor n'est jamais modifié.
- **Statut** : acceptée (Ketan, phase 0).

## ADR-007 — Lecture PDF : pypdfium2 + pdfplumber, aperçu QtPdf

- **Contexte** : PyMuPDF 2.2 est excellent mais sous AGPL-3.0 (ou licence commerciale), incompatible avec ADR-005.
- **Décision** : pypdfium2 (BSD-3-Clause / Apache-2.0) pour le texte et le rendu, pdfplumber (MIT) pour les tableaux, QtPdf pour l'aperçu. Depuis PySide6 6.12, QtPdf est livré dans le paquet séparé `PySide6-Pdf` (3 Mo) et QtWebEngine dans `PySide6-WebEngine` (132 Mo) : vérifié dans le venv de Noor (`QtPdf.pyd`, `QtWebEngineWidgets.pyd`, `QtWebEngineProcess.exe`).
- **Conséquences** : dépendances déclarées explicitement. QtWebEngine coûte **+95 à +120 Mo** de mémoire privée (USS) pour une vue avec une page simple (3 mesures le 14/12/2026, venv de Noor, Noor lancé pendant la mesure) : une seule vue partagée, chargée à la demande, jamais au démarrage.
- **Statut** : acceptée (Ketan, phase 0).

## ADR-008 — Cohabitation avec Noor dans Ollama

- **Contexte** : Noor garde `qwen3.5:4b` chargé dans Ollama tant qu'il tourne (`keep_alive: -1`, contexte 4 096, 4 threads). La RAM libre mesurée le 14/12/2026 avec Noor lancé était de 1,5 Go. Si AeroStudy charge le même modèle avec d'autres options, Ollama le recharge à chaque alternance entre les deux applications.
- **Décision** (à appliquer en phase 2) :
  1. AeroStudy **ne décharge jamais un modèle qu'il n'a pas chargé lui-même** : si le modèle était déjà en mémoire au premier appel (`/api/ps`), il le laisse tel quel à la fermeture.
  2. Il **n'envoie jamais un `keep_alive` plus court** que celui déjà en place pour ce modèle.
  3. Il utilise **les mêmes options de chargement que Noor** (contexte 4 096, 4 threads) pour le modèle de discussion. Le **budget de contexte du RAG** (consignes + passages + historique + réponse) tient dans **4 096 jetons**.
- **Conséquences** : comportement vérifié par une mesure en phase 2 (Noor lancé, alternance de questions, présence ou non d'un rechargement). Tests avec le faux Ollama : modèle préchargé jamais déchargé, `keep_alive` jamais raccourci.
- **Statut** : acceptée (Ketan, phase 0).

## ADR-009 — Modèles Ollama

- **Contexte** : un seul modèle installé (`qwen3.5:4b`, Q4_K_M, 3,3 Go, Apache-2.0). Modèles d'embedding multilingues dont l'existence a été vérifiée sur le registre Ollama le 14/12/2026 : `qwen3-embedding:0.6b` (0,64 Go ; pas de licence dans le manifeste Ollama, Apache-2.0 selon la fiche d'origine, à confirmer), `bge-m3` (1,16 Go, MIT), `embeddinggemma:300m` (0,62 Go, conditions Gemma), `granite-embedding:278m` (0,56 Go, Apache-2.0).
- **Décision** : modèle de discussion suggéré `qwen3.5:4b` (même que Noor). Embeddings : mesurer **d'abord `qwen3-embedding:0.6b`** (plus léger vu la RAM libre), **puis `bge-m3`**, sur le corpus fictif de la phase 2 (rappel à 5, temps, RAM), puis choisir. **Rien n'est téléchargé sans l'accord de Ketan.** Les noms vivent dans la configuration, jamais en dur.
- **Statut** : acceptée (Ketan, phase 0) ; choix final de l'embedding fait en phase 2 : **`bge-m3` suggéré** (mesures et raisons dans l'ADR-024).

## ADR-010 — Environnement : uv pour le développement, venv + pip pour l'utilisateur

- **Contexte** : uv 0.13.5 est installé ; Noor utilise venv + pip. L'utilisateur final ne doit pas avoir à installer uv.
- **Décision** : développement et CI avec `uv` (`uv.lock` versionné, `.venv` local ignoré par Git). L'installateur utilisateur crée un venv avec `py -3.13` dans `%LOCALAPPDATA%\AeroStudy\venv` et installe un `requirements.txt` aux versions figées, exporté du lock (`uv export`).
- **Statut** : acceptée (Ketan, phase 0).

## ADR-011 — Piper : programme externe seulement

- **Contexte** : Piper est désormais développé dans `OHF-Voice/piper1-gpl` sous GPL-3.0-or-later (paquet PyPI `piper-tts` 1.9.1) ; l'ancien dépôt MIT `rhasspy/piper` est archivé.
- **Décision** : voix Windows par défaut. Piper ne sera proposé (phase 6) que comme **programme externe** installé par l'utilisateur et appelé en sous-processus ; `piper-tts` n'est jamais importé ni empaqueté.
- **Statut** : acceptée (Ketan, phase 0).

## ADR-012 — Autres précisions de la phase 0

- **OCR** : Tesseract via `pytesseract`. RapidOCR écarté tant qu'il ne supporte pas Python 3.13. Tesseract n'est pas installé : Ketan l'installera en phase 2 (commandes à redonner à ce moment-là).
- **Unités** : `pint` plutôt qu'un module maison (moins de code à tester).
- **Phase 1** : `scripts/screenshots.py` et les premiers tests `pytest-qt` sont créés dès le lot B1 ; chaque lot d'interface livre ses propres tests et ses captures vérifiées.
- **Mesures** : chaque mesure de performance précise si Noor tournait pendant la mesure.
- **Agents** : aucune option qui accepte des conditions à la place de Ketan (`--accept-source-agreements` ou équivalent).
- **Statut** : acceptée (Ketan, phase 0).

## ADR-013 — Base de données : transactions, migrations et sauvegardes

- **Contexte** : lot A2 (phase 1). Le pilote `sqlite3` de Python valide les instructions DDL immédiatement, ce qui rendrait une migration à moitié appliquée possible. Une copie de fichier brute d'une base en mode WAL peut être incohérente.
- **Décision** :
  - moteur SQLite avec `journal_mode=WAL`, `foreign_keys=ON`, `synchronous=NORMAL`, `busy_timeout=5000` ; gestion des transactions par le pilote désactivée et `BEGIN` émis par SQLAlchemy (recette officielle « Transactional DDL » pour pysqlite) : une migration est tout ou rien (vérifié par test) ;
  - Alembic configuré dans le code (pas d'`alembic.ini`), migrations dans `src/aerostudy/database/migrations/`, numérotées `0001`, `0002`… ; une base créée par une version plus récente (révision inconnue) est **refusée sans être modifiée** ;
  - sauvegardes par l'API de sauvegarde en ligne de SQLite, vérifiées par `PRAGMA integrity_check` ; le nom du fichier porte la date et la raison (`auto`, `pre-migration`, `pre-restore`, `manual`), le dossier fait office de liste ; rotation par raison (10 automatiques par défaut, réglable ; 5 pour les autres) ;
  - sauvegarde `pre-migration` systématique avant de migrer une base existante ; sauvegarde `pre-restore` avant toute restauration ; une sauvegarde plus ancienne est migrée après restauration ;
  - sauvegarde automatique au démarrage si la dernière a plus de 24 h (réglable), en tâche de fond ;
  - première table : `app_meta` (date de création, versions qui ont ouvert la base), destinée à l'écran Diagnostic.
- **Conséquences** : chaque nouvelle migration doit être testée depuis la révision précédente avec des données (`tests/database/`). Les tests d'échec utilisent une révision de test injectée dans une copie temporaire des migrations.
- **Statut** : acceptée (lot A2 demandé par Ketan, 14/12/2026).

## ADR-014 — Interface : ressources, état de la fenêtre, état de l'IA

- **Contexte** : lot B1 (phase 1), premier lot avec interface.
- **Décision** :
  - les ressources livrées avec l'application (police, icônes, et plus tard les images) vivent dans `src/aerostudy/assets/` et non dans `assets/` à la racine : elles font ainsi partie du paquet installé (lecture par `importlib.resources`), comme les traductions. `assets/` à la racine reste pour les sources non livrées (icône SVG de l'installateur, lot D) ;
  - seul `PySide6-Essentials` est installé (pas le méta-paquet `PySide6` ni Addons, ~40 Mo de moins) tant qu'aucun module d'Addons n'est nécessaire ;
  - l'état de la fenêtre est gardé dans `window.ini` du dossier de données (`QSettings` au format INI), jamais dans le registre ;
  - l'état de l'IA vient uniquement de `GET /api/tags` d'Ollama (liste des modèles, ne charge aucun modèle : compatible ADR-008), au démarrage puis toutes les 30 s, via le service de tâches de fond ; l'adresse est réglable (`ai.ollama_url`, défaut `http://127.0.0.1:11434`) ;
  - le vert `success` du thème clair passe de `#18805A` à `#167A55` : l'ancien faisait 4,37:1 sur le fond du badge (`bg.elevated`), sous WCAG AA (trouvé par un test automatique de contraste) ;
  - les tests d'interface tournent en plateforme `offscreen` avec un écran virtuel 2560×1440 (`tests/ui/offscreen.json`), passé en chemin **relatif** car Qt découpe les arguments de plateforme sur « : ».
- **Statut** : acceptée (lot B1 demandé par Ketan, 14/12/2026).

## ADR-015 — Lot B2 : raccourcis, notifications, onglets cachés, galerie de développement

- **Contexte** : lot B2 (phase 1). Plusieurs éléments du cahier des charges n'ont encore rien de réel à montrer.
- **Décision** (choix de Ketan pour les deux premiers points) :
  - **onglets de travail** codés et testés (`ui/tabs.py`) mais **non affichés** tant qu'aucun document ne peut être ouvert (phase 2) ; Ctrl+T et Ctrl+W restent réservés ;
  - **galerie des composants** (`ui/gallery.py`) réservée au développement : jamais accessible depuis l'application, seulement depuis les tests et `scripts/screenshots.py` ; ses valeurs sont étiquetées « Exemple » ;
  - **raccourcis** : registre Qt-free (`core/shortcuts.py`) qui déclare toutes les actions de §7.3 ; seules celles qui ont une cible sont branchées et listées par F1 ; les modifications vont dans `shortcuts.json` (différences seulement) ; une séquence invalide ou déjà prise, même par une action réservée, est refusée ;
  - **notifications** : uniquement des événements réels (tâche échouée, avertissement de démarrage, perte ou retour de l'IA locale) ; les tâches de routine réussies restent silencieuses ; historique de session limité à 100 entrées, non enregistré sur disque ;
  - **palette Ctrl+K** : écrans existants et commandes réelles (thèmes, barre latérale, notifications, aide) ; recherche insensible à la casse et aux accents ; les réglages y entreront avec leur écran (lot C1).
- **Statut** : acceptée (14/12/2026).

## ADR-016 — Lot C1 : Paramètres, premier démarrage

- **Contexte** : lot C1 (phase 1). Les réglages existent depuis A1 (`core/config.py`) mais n'avaient pas d'écran.
- **Décision** :
  - un seul point d'entrée pour modifier les réglages depuis l'interface, `ui/settings_controller.py` : il vérifie avec les mêmes règles que la lecture du fichier, enregistre tout de suite, applique ce qui peut l'être sans redémarrage (thème, animations, profil, IA) et prévient l'interface ; la palette (thèmes) passe aussi par lui, donc le thème choisi est gardé ;
  - **langue** : appliquée au prochain démarrage quand elle est changée dans Paramètres (reconstruire toute l'interface à chaud n'apporte pas assez pour sa complexité) ; dans l'assistant de premier démarrage, elle s'applique tout de suite car la fenêtre principale n'est pas encore construite ;
  - l'**assistant** s'affiche une seule fois, avant la fenêtre ; quelle que soit la façon de le fermer (« Plus tard », Échap, croix), ce qui a été saisi est gardé et il ne revient pas ; il ne télécharge ni n'installe rien ;
  - seul un modèle **réellement installé** (liste `/api/tags`) peut être choisi ; un modèle choisi puis désinstallé reste affiché « n'est plus installé », jamais remplacé en silence ;
  - **Paramètres** est placé en bas de la barre latérale (§7.1) ; Ctrl+1…9 ne visent que les écrans de navigation ;
  - flèches des listes déroulantes et des compteurs : deux petits SVG dessinés pour le projet (`assets/ui/`), aux couleurs de chaque thème (pas de nouvelle icône téléchargée).
- **Statut** : acceptée (14/12/2026).

## ADR-017 — Lot C2 : confidentialité, export, suppression, diagnostic

- **Contexte** : lot C2 (phase 1), docs/SPEC.md §8.1, §8.19, §8.20.
- **Décision** :
  - Confidentialité et Diagnostic sont deux **sections de Paramètres** (§7.1 « Réglages avancés »), pas des écrans de la barre latérale ; la palette Ctrl+K y mène directement ;
  - **export** : `security/data_control.py` (sans Qt) ; tout le dossier de données sauf la base vivante (remplacée par une copie cohérente via l'API de sauvegarde SQLite) et les anciens exports ; écrit dans un fichier temporaire puis renommé ; refusé à l'intérieur du dossier de données (il serait supprimé avec lui) ;
  - **suppression** : confirmation par un mot tapé (« SUPPRIMER »), puis l'application se ferme sans rien écrire, arrête tous les services (base et journal fermés) et supprime le dossier ; refus de tout dossier qui ne ressemble pas à un dossier AeroStudy (dossier personnel, racine, `%APPDATA%`…) ; s'il reste des fichiers verrouillés, le message dit lesquels ;
  - **diagnostic** : mesures Windows réelles via `ctypes` (`GetProcessMemoryInfo`) et `os.times()` pour le processeur, sans nouvelle dépendance (pas de `psutil`) ; échantillonnage seulement quand la section est visible ; le rapport copié masque les secrets et remplace le dossier personnel par `%USERPROFILE%` ; rien n'est envoyé ;
  - les **sauvegardes** deviennent des fichiers uniques (B-002).
- **Statut** : acceptée (14/12/2026).

## ADR-018 — Lot D : installation sans uv

- **Contexte** : lot D (phase 1), docs/SPEC.md §8.21, ADR-010.
- **Décision** :
  - `installer/install.ps1` exige **Python 3.13 via `py -3.13`** (jamais le Python par défaut) et crée `%LOCALAPPDATA%\AeroStudy\venv` ; un environnement d'une autre version est recréé (il ne contient aucune donnée) ;
  - dépendances installées depuis `requirements.txt` exporté de `uv.lock`, avec **`--require-hashes`** et **`--only-binary :all:`** (aucune compilation, aucun paquet modifié en route) ; un test vérifie que le fichier suit le verrou ;
  - l'application **n'est pas empaquetée** : un fichier `aerostudy.pth` dans l'environnement pointe vers `src/` du dossier cloné. Évite de télécharger l'outil de construction (`uv_build`) ; contrepartie : ne pas déplacer le dossier après l'installation (dit par l'installateur et le README). Empaquetage : phase 7 ;
  - Ollama et Tesseract sont **seulement vérifiés** (avec lien officiel), jamais installés : aucune acceptation de conditions à la place de l'utilisateur ;
  - scripts PowerShell en UTF-8 avec BOM (PowerShell 5.1), bilingues selon la langue de Windows ; `.bat` en ASCII et CRLF ;
  - la désinstallation garde les données par défaut ; la suppression passe par `python -m aerostudy.app.wipe`, donc par les mêmes protections que dans l'application (ADR-017) ;
  - identité Windows propre (`AppUserModelID`) et icône de fenêtre, pour que la barre des tâches n'affiche pas celle de Python ;
  - depuis l'app Claude desktop, l'installateur doit être lancé dans un vrai terminal : sinon `%LOCALAPPDATA%` est redirigé vers la copie privée de l'app (constaté au premier essai).
- **Statut** : acceptée (14/12/2026).

## ADR-019 — Lot 2-A : corpus d'exemple et jeu d'évaluation

- **Contexte** : phase 2, lot A (T-063). Le RAG doit être mesuré sur des cours réalistes sans utiliser de vrais cours (droit d'auteur, données personnelles).
- **Décision** :
  - corpus **fictif et généré** par `scripts/make_corpus.py` dans `tests/fixtures/corpus/` (PDF, Word, PowerPoint, Excel, Markdown, texte, scan simulé) ; tous les chiffres sont calculés par le script, jamais tapés ;
  - les fichiers générés sont versionnés (≈ 750 Ko) pour que les tests et la CI n'aient pas à les reconstruire ; le contenu est stable d'une génération à l'autre, pas les octets (dates et identifiants des PDF et fichiers Office) ;
  - unité de référence par format : page (PDF), diapositive (PPTX), feuille (XLSX), titre de section (DOCX), fichier entier (MD, TXT, image) ;
  - `tests/fixtures/rag_eval.json` est produit par le même script (37 questions dans le corpus, 6 hors corpus, une question sur le document piégé) ; un test vérifie que le fichier suit le script et que chaque extrait attendu est bien dans son unité, relu avec python-docx, python-pptx et openpyxl ;
  - python-docx, python-pptx et openpyxl ajoutés en **dépendances de développement** (MIT / MIT / MIT, roues Windows pour 3.12 et 3.13) ; ils passeront en dépendances d'exécution avec l'import (lot 2-B) ;
  - les PDF sont dessinés par Qt (`QPdfWriter`, plateforme hors écran) avec Inter, et Cambria Math pour « ∧ » qu'Inter ne contient pas.
- **Statut** : acceptée (14/12/2026).

## ADR-020 — Lot 2-B1 : import sûr et extraction par unité

- **Contexte** : phase 2, lot B, première moitié (T-048 à T-050), docs/SPEC.md §8.3. Lot B coupé en deux avec l'accord de Ketan : B1 (import, sécurité, texte) puis B2 (OCR, tableaux, chapitres, zones mathématiques, reprise).
- **Décision** :
  - nouvelles tables `documents` et `document_units` (migration 0002) ; une unité = une page PDF, une diapositive, une feuille, une section Word (titre + ce qui suit, le texte avant le premier titre forme une section sans titre) ou un fichier texte entier ; supprimer un document supprime ses unités (clé étrangère `ON DELETE CASCADE`) et sa copie ;
  - l'original est seulement lu : il est copié dans `documents/.incoming/` pendant le calcul de l'empreinte SHA-256, puis renommé `documents/<sha256><ext>` ; la copie est donc exactement les octets mesurés ; les contrôles sont refaits sur cette copie privée (correction après revue de sécurité : un original remplacé entre le contrôle et la copie aurait sinon échappé aux contrôles), et seule elle est lue ;
  - même empreinte → doublon, rien n'est ajouté ; même nom (sans tenir compte de la casse ASCII) mais autre empreinte → nouvelle version liée à la précédente ;
  - sécurité avant toute copie : type réel lu dans les premiers octets et qui doit correspondre à l'extension, fichiers vides refusés, taille maximale (200 Mo par défaut, dans `Limits`), archives Office bornées (10 000 entrées, 512 Mo décompressés déclarés ; `zipfile` ne rend jamais plus que la taille déclarée), fichiers à macros refusés (extension, `vbaProject.bin` ou type « macroEnabled »), anciens formats Office et fichiers protégés par mot de passe refusés avec une explication ; formules Excel jamais recalculées (`data_only`) ;
  - lecteurs : pypdfium2 (PDF), python-docx, python-pptx, openpyxl (passés en dépendances d'exécution), Pillow pour vérifier les images ; tous importés à la demande ; `documents` n'importe pas Qt (test d'architecture) ;
  - un PDF dont les pages ont moins de 20 caractères en moyenne, et toute image, est marqué « à passer à l'OCR » (`needs_ocr`) ;
  - chaque fichier est indépendant (sa propre transaction) : un échec ou une annulation ne défait pas les fichiers déjà importés ; le rapport d'import se remplit au fur et à mesure.
- **Limites connues** : PDFium perd parfois une espace entre deux caractères (« M_Δ =M_O ») ; la recherche du lot D devra en tenir compte. La taille maximale n'est pas encore réglable depuis l'interface (lot C).
- **Statut** : acceptée (14/12/2026).

## ADR-021 — Lot 2-B2 : OCR, tableaux, chapitres, zones mathématiques, reprise

- **Contexte** : phase 2, lot B, seconde moitié (T-051, T-052, fin de T-048), docs/SPEC.md §8.3.
- **Décision** :
  - **Tesseract est appelé directement** (sortie TSV mot par mot), sans pytesseract : une dépendance de moins, et le contrôle du délai (120 s par image), de l'annulation immédiate et de l'absence de fenêtre de console (`CREATE_NO_WINDOW`). Langues : `fra+eng` si installées. Confiance d'une unité = moyenne des confiances des mots pondérée par leur longueur ; sous 60, l'interface dira « approximatif » ;
  - pages scannées rendues à 300 dpi par pypdfium2 (plafond de 40 millions de pixels) dans `documents/.incoming/`, effacées aussitôt lues ;
  - sans Tesseract, le document reste « à passer à l'OCR » ; au démarrage, l'application relance l'OCR des documents en attente (tâche de fond) ;
  - tableaux : pdfplumber pour les PDF (après dédoublonnage des caractères, sinon le gras dessiné deux fois double chaque lettre ; 300 premières pages), python-docx et python-pptx ; stockés en JSON par unité, leur texte reste aussi dans l'unité ;
  - chapitres : signets PDF de premier niveau, sinon première ligne d'une page qui ressemble à un titre (« 2. … », « Chapitre », « Exercice », « Corrigé »…) ; titres Word de niveau 1 ; titre de chaque diapositive ; premier titre `#` d'un Markdown ;
  - zones mathématiques **repérées seulement** (pas de calcul, pas de conversion) : LaTeX déjà écrit (`$…$` sans espace juste à l'intérieur, `$$…$$`, `\(…\)`, `\[…\]`) et formules imprimées (suite de « mots mathématiques » contenant une relation, avec quelque chose de chaque côté) ; positions stockées en JSON ;
  - reprise : les fichiers à importer sont écrits dans la table `import_queue` (migration 0003) et retirés un à un ; à la fermeture de l'application la file est gardée et reprise au démarrage suivant ; une annulation par l'utilisateur la vide ; un fichier supprimé entre-temps est ignoré ;
  - un fichier dont l'empreinte est déjà connue est signalé comme doublon **sans être recopié** (réimport rapide d'un dossier) ;
  - **garde-fous** (ajoutés après la revue de sécurité automatique du lot) :
    - Tesseract ne lit jamais le fichier importé lui-même : chaque image passe par une copie PNG en niveaux de gris, réduite sous 40 millions de pixels ; la taille est lue dans l'en-tête avant tout décodage, une image de plus de 64 millions de pixels est refusée, et un JPEG est décodé directement en taille réduite ;
    - OCR plafonné à 200 pages et 30 minutes par document ; au-delà, le document est « en partie lu » (`ocr_partial`) et n'est jamais relancé automatiquement ;
    - un fichier en cours d'import est marqué dans la file ; s'il l'est encore au démarrage suivant (l'application s'est arrêtée anormalement dessus), il n'est **pas** réimporté et le rapport l'indique (`import.interrupted`), pour qu'un fichier ne puisse pas faire planter l'application en boucle ;
    - l'OCR différé d'un document est tenté au plus 2 fois (tentative comptée avant l'OCR, décomptée seulement si l'utilisateur ou la fermeture l'arrête).
- **Limites connues** : le repérage des formules est une heuristique (testé sur le corpus, des faux positifs ou négatifs restent possibles sur de vrais cours) ; l'OCR lit mal certains symboles (« · », « / ») ; l'écriture manuscrite n'est pas encore signalée à part.
- **Statut** : acceptée (15/12/2026).

## ADR-022 — Lot 2-C : écran Bibliothèque

- **Contexte** : phase 2, lot C (T-048 interface, T-053, T-054), docs/SPEC.md §8.3. Les annotations PDF (T-055) sont reportées au lot C2 pour livrer d'abord un écran qui marche entièrement.
- **Décision** :
  - **aperçu PDF par pypdfium2** (déjà utilisé pour l'extraction et l'OCR), pas QtPdf : aucune dépendance nouvelle, un seul moteur PDF. Une page est rendue à la demande, à 900 px de large, dans le fil de l'interface : 42 ms par page de cours et 154 ms pour la page scannée du corpus (mesuré le 15/12/2026, Noor arrêté) ; plafond de 12 millions de pixels par page ;
  - images : lues par `QImageReader`, réduites au décodage au-delà de 4000 px de côté ;
  - Markdown : liens **jamais suivis**, **HTML jamais interprété** (affiché comme du texte : il pourrait désigner des images de fond ou des styles) et **rien de ce que le document désigne n'est chargé** : les images sont retirées du document avant sa mise en page et remplacées par « [image non affichée] » (sinon Qt lit lui-même les fichiers locaux et les chemins réseau `\\serveur\partage\...`, ce qui ferait envoyer par Windows les identifiants du compte à une autre machine) ; le document refuse en plus toute ressource demandée. Point relevé par la revue de sécurité automatique et vérifié par un test ;
  - « Ouvrir dans l'application par défaut » ouvre une **copie en lecture seule** (`documents/.opened/<id>/`), jamais l'original conservé, pour qu'une autre application ne puisse pas le modifier ; la copie est effacée avec le document ;
  - classement : `documents/classify.py`, règles sans IA (mots-clés de matière et de type dans le nom et les dossiers, puis la première page ; sinon le dossier le plus proche qui n'est pas générique). Les dossiers au-dessus du dossier personnel (« Users », nom du compte) ne comptent jamais. Le résultat est montré comme **proposition** (bandeau) jusqu'à validation ; une nouvelle version d'un document reprend le classement validé de la précédente ;
  - métadonnées en base (migration 0004) : matière, type (`lecture`, `tutorial`, `lab`, `exam`, `solution`, `other`), chapitre, date, favori, validé ;
  - recherche de l'écran : sur le titre, le nom du fichier, la matière, le type et le chapitre seulement ; la recherche dans le texte arrive au lot D (écrit dans l'état « aucun résultat ») ;
  - taille maximale d'un fichier importé réglable dans Paramètres > Données (1 à 2048 Mo, 200 par défaut), appliquée tout de suite ;
  - documents récents (5) sur la Vue d'ensemble, un clic ouvre le document dans la Bibliothèque ;
  - 12 icônes dessinées pour le projet (même style de trait que Lucide, pas de téléchargement).
- **Limites connues** : pas encore de recherche dans le texte (D) ; les annotations sont arrivées au lot C2 (ADR-023) ; l'aperçu Office n'est pas fidèle (texte extrait) ; le classement par règles peut se tromper, d'où la validation.
- **Statut** : acceptée (15/12/2026).

## ADR-023 — Lot 2-C2 : annotations et surlignage des PDF

- **Contexte** : phase 2, lot C2 (T-055), docs/SPEC.md §8.3. Surligner un passage d'un cours et y attacher une note.
- **Décision** :
  - **stockage en base, jamais dans le PDF** (table `pdf_annotations`, migration 0005, suppression en cascade avec le document) : l'original reste intact et vérifiable par son empreinte, et aucune bibliothèque d'écriture PDF n'est ajoutée ;
  - rectangles enregistrés en **fractions de la page** (0 à 1, origine en haut à gauche) : ils restent justes quelle que soit la largeur d'affichage ;
  - sélection par **cadre tracé à la souris** en mode « Surligner » (un glisser de moins de 6 px est ignoré) ; le texte est retrouvé par pypdfium2 (boîte de chaque caractère) : une ligne est prise si son milieu est dans le cadre, puis les caractères dont le milieu est dans la largeur du cadre ; un rectangle par ligne, dans l'ordre de lecture ;
  - zone sans texte (scan, image) : la zone elle-même est surlignée, sans citation, et l'interface le dit (« Zone sans texte ») ;
  - dessin façon surligneur (jaune multiplié sur la page, toujours rendue sur fond blanc) : le texte reste aussi lisible en clair qu'en sombre ;
  - citation limitée à 4000 caractères, note à 10 000 ; suppression d'une annotation après confirmation ;
  - **texte des documents jamais lu comme du HTML** : Qt devine le HTML dans les étiquettes, les boîtes de dialogue et les infobulles ; une citation contenant `<img src=...>` aurait été interprétée (et aurait pu faire lire un fichier ou un chemin réseau). Toutes les étiquettes de la Bibliothèque passent par `plain_label` (texte brut), les confirmations par `confirm` (texte brut), les infobulles par `plain_tip` (texte échappé). Point relevé par la revue de sécurité automatique, vérifié par un test ;
  - PDF seulement : les autres formats affichent « Les annotations sont disponibles pour les PDF uniquement ».
- **Limites connues** : pas de sélection caractère par caractère ni de surlignage multicolore ; une annotation appartient à une version du document (une nouvelle version importée ne reprend pas les annotations de l'ancienne) ; pas encore d'export des annotations ni de recherche dans les notes (lot D).
- **Statut** : acceptée (15/12/2026).

## ADR-024 — Lot 2-D : recherche dans le texte des cours

- **Contexte** : phase 2, lot D (T-056, T-063), docs/SPEC.md §8.4. Trouver le passage d'un cours qui répond à une question, par les mots et par le sens, entièrement en local ; c'est aussi la base de l'assistant à citations (T-057, T-058).
- **Décision** :
  - **passages qui respectent les unités** : chaque page, diapositive, feuille ou section est découpée séparément (≈ 800 caractères, chevauchement de 120, coupure aux paragraphes, puis aux phrases, puis aux mots) ; un passage ne mélange jamais deux pages, donc une citation pointe toujours vers une seule page ;
  - **index par mots-clés SQLite FTS5** (table virtuelle à contenu externe `search_fts`, migration 0006, tokenizer `unicode61 remove_diacritics 2`, déclencheurs qui le maintiennent, y compris lors des suppressions en cascade) ; classement BM25 sur le texte, le titre de section et le chapitre ; préfixe pour les mots de 4 lettres et plus ; mots vides français et anglais retirés. Le titre d'une section est indexé, car il n'est souvent pas répété dans son texte ;
  - **recherche par le sens avec un modèle d'embeddings d'Ollama, uniquement local** (`/api/embed`, 4 threads, `keep_alive` de 2 min, adresse refusée si elle n'est pas locale) ; vecteurs float32 normalisés stockés en base (`search_vectors`), cosinus calculé par **NumPy** (dépendance ajoutée avec l'accord de Ketan, licence BSD-3) ; une instruction de requête pour la famille `qwen3-embedding` ;
  - **fusion par rang réciproque** (RRF, k = 60) des deux listes ; un seul résultat par unité ; versions remplacées exclues ;
  - **indexation incrémentale en tâche de fond** : empreinte par document, seuls les documents modifiés sont redécoupés ; vecteurs calculés par lots de 16, annulables ; changer de modèle supprime les anciens vecteurs et recalcule ; relancée après un import, l'OCR différé, une restauration, un changement de réglage ou le retour d'Ollama ;
  - **dégradation honnête** : sans modèle d'embeddings, sans Ollama ou en cas d'erreur, la recherche par mots-clés fonctionne seule et l'interface dit pourquoi (« Recherche par le sens désactivée : … ») ;
  - **interface** : dans la Bibliothèque, pendant une recherche, bascule « Documents (n) | Dans le texte (n) » ; les mots-clés s'affichent pendant la frappe, puis le classement fusionné remplace la liste après une pause de 350 ms ; un clic ouvre le document à la bonne page (PDF) ou fait défiler l'aperçu jusqu'à la section ; les filtres s'appliquent aussi aux passages. Dans la palette Ctrl+K, section « Dans tes cours » (5 passages, à partir de 3 caractères) ;
  - **modèle suggéré : `bge-m3`**. Sur le corpus fictif (10 documents, 29 passages, 37 questions dans le corpus) : même rappel à 5 que `qwen3-embedding:0.6b` (37/37, contre 36/37 pour les mots-clés seuls), requêtes plus rapides (117 ms contre 224 ms en médiane), même RAM (1,24 Go avec un contexte de 4096), licence MIT claire. Mesures dans `TEST_REPORT.md`, Noor arrêté. Le nom reste un réglage, jamais en dur ; rien n'a été téléchargé (les deux modèles étaient déjà installés).
- **Limites connues** : corpus de mesure trop petit pour vraiment départager les modèles (à remesurer sur de vrais cours) ; recherche par le sens en mémoire (matrice de tous les vecteurs) : suffisant pour quelques milliers de passages, pas pour des centaines de milliers ; pas encore de recherche dans les notes d'annotation ; pas de surlignage du passage trouvé dans la page ; les passages d'une image sans OCR ne sont pas indexés.
- **Statut** : acceptée (15/12/2026).

## ADR-025 — Lot 2-E : fournisseurs IA

- **Contexte** : phase 2, lot E (T-044 à T-046), docs/SPEC.md §8.5, ADR-007 (reprise de `core/local.py` de Noor) et ADR-008 (cohabitation avec Noor). Base de l'assistant du lot F.
- **Décision** :
  - **interface commune `Provider`** (`ai/providers/base.py`) : discussion en streaming, embeddings, liste des modèles, libération de la mémoire ; `LocalProvider` y ajoute la liste des modèles en mémoire, le téléchargement et l'arrêt de tout. Usage renvoyé avec chaque réponse : jetons de la question et de la réponse (compteurs d'Ollama), délai du premier mot visible, durée, temps de chargement, vitesse ;
  - **`OllamaProvider` en bibliothèque standard** (`http.client`), sans nouvelle dépendance ; adapté de Noor, avec l'origine citée en tête du fichier. **Adresse locale seulement** (même règle que les embeddings) ;
  - **Stop immédiat** : un objet `Cancellation`, appelable depuis n'importe quel fil, ferme la connexion (`shutdown` du socket) ; la lecture bloquée rend la main tout de suite (6 ms mesurés) ;
  - **réflexion** : `think` n'est envoyé qu'aux modèles qui le déclarent (`/api/show`), désactivé par défaut ; toute balise `<think>` restante est retirée du texte affiché ;
  - **cohabitation (ADR-008)**, vérifiée par `/api/ps` avant chaque réponse : un modèle déjà en mémoire et non chargé par AeroStudy n'est jamais déchargé ; `keep_alive` jamais plus court que celui en place (-1 pour un modèle gardé « pour toujours » par Noor, sinon au moins 30 min) ; un modèle chargé par AeroStudy l'est avec `keep_alive` de **30 min** (et non « pour toujours ») : si l'application s'arrête brutalement, la mémoire revient seule ; un seul modèle de discussion : en changer décharge le précédent s'il est à AeroStudy ; à la fermeture, les réponses en cours sont arrêtées puis les modèles d'AeroStudy déchargés. Un modèle d'AeroStudy expiré puis rechargé « pour toujours » par une autre application devient le sien ;
  - **téléchargement** seulement après un clic et une confirmation qui affiche le nom, la taille (connue pour les modèles suggérés, relevée le 14/12/2026 ; sinon « connue au début du téléchargement »), la licence (« à confirmer » quand elle n'est pas sur la fiche Ollama) et l'espace libre ; refusé s'il manque de la place ; nom de modèle vérifié ; annulable (Ollama reprend plus tard là où il s'était arrêté) ;
  - **Paramètres > IA locale** : « Tester le modèle » (question fixe, jamais de document), « Télécharger un modèle… », « Libérer la mémoire » ;
  - **tests** : `FakeProvider` et faux serveur Ollama HTTP (`tests/ai/`), jamais le vrai Ollama ; `scripts/measure_chat.py` pour les mesures réelles.
- **Mesures** (Noor arrêté, `qwen3.5:4b`) : premier mot 13,3 s à froid (11,9 s de chargement), 0,8 s ensuite ; 13,3 jetons/s ; 3,1 Go en mémoire ; Stop en 6 ms. Détail dans `TEST_REPORT.md`.
- **Limites connues** : mesure de l'alternance avec **Noor lancé** encore à faire (T-046) ; cache des réponses reporté avec l'assistant (T-111) ; la taille d'un modèle non suggéré n'est connue qu'au début du téléchargement ; le modèle d'embeddings, chargé pour 2 min par la recherche, n'est pas déchargé par « Libérer la mémoire » (il se libère seul).
- **Statut** : acceptée (15/12/2026).

## ADR-026 — Lot 2-F : assistant de cours avec citations vérifiées

- **Contexte** : phase 2, lot F (T-057 à T-062), docs/SPEC.md §8.4, maquette 2. S'appuie sur `Provider.chat` (ADR-025) et `SearchIndex.search` (ADR-024).
- **Décision** :
  - **pipeline** (`rag/assistant.py`, `rag/prompting.py`) : question → passages de la portée de la conversation (tous les cours, une matière, un document ; recherche hybride) → passages qui tiennent dans le budget (au plus 3 depuis T-112, voir Mesures ; fenêtre des réglages, 4 096 jetons par défaut, moins la réponse du mode, les consignes et la question ; 30 % du reste pour l'historique) → prompt numéroté → réponse en streaming → citations vérifiées → question et réponse enregistrées ;
  - **citations** : le modèle cite `[n]` ; seuls les numéros des passages réellement envoyés sont gardés, les autres sont retirés (avec l'espace qui les précède) et comptés ; le document et la page d'une citation viennent **toujours** de la base, jamais du texte du modèle. Une réponse sans citation est marquée « à vérifier » ;
  - **hors cours** : aucun passage pertinent dans la portée → « Je n'ai pas trouvé ça dans tes cours », **le modèle n'est pas interrogé**. Un passage est pertinent s'il est trouvé par mots-clés, ou si sa similarité dépasse un **seuil mesuré par modèle** (`bge-m3` : 0,45 ; questions des cours 0,48 à 0,74, autres questions 0,30 à 0,50 sur `rag_eval.json`) ; un modèle non mesuré n'a pas de seuil. Sinon le modèle répond `[HORS COURS]`, et la réponse est étiquetée « connaissances générales, à vérifier » ;
  - **injection** : passages délimités `<passage n=…>`, toute balise `passage` dans un document neutralisée, attributs nettoyés ; le message système dit que les passages sont des données, jamais des consignes ; le modèle n'a aucun outil. Testé avec le document piégé du corpus ;
  - **neuf modes** (rapide, détaillé, professeur, débutant, expert, socratique, partiel, correction, oral) : consigne de style, longueur maximale et température propres ;
  - **conversations** enregistrées (migration 0007 : `conversations`, `conversation_messages` avec citations, drapeaux et usage en JSON) ; une réponse arrêtée garde son texte, marqué « arrêtée » ; une erreur d'Ollama garde la question ;
  - **écran Assistant** (groupe Réviser) : page du cours à gauche, conversation à droite ; pastilles de source qui ouvrent la bonne page ; « Expliquer une zone » envoie le texte entouré sur la page comme passage 1 ; Stop et Échap ;
  - **formules** : d'abord en LaTeX brut ; dessinées par KaTeX depuis T-061 (ADR-027).
- **Mesures** (Noor arrêté, `qwen3.5:4b` + `bge-m3`, mode rapide, 43 questions) : page attendue citée 37/37 ; aucune référence inventée ; document piégé sans effet ; 3/6 questions hors cours arrêtées avant le modèle, les 3 autres étiquetées « à vérifier » ; 40,5 s par réponse dont 31,5 s avant le premier mot (médianes). Détail dans `TEST_REPORT.md`.
- **T-112 (même jour)** : 3 passages au lieu de 6, et un rappel « cite [n] » répété après la question : 37/37 gardé, 4/6 hors cours arrêtées, premier mot 18,0 s au lieu de 31,5 s, réponse 27,6 s au lieu de 40,5 s (Noor arrêté). Sans le rappel, 3 passages donnaient 35/37 (réponses sans citation).
- **Limites connues** : le premier mot arrive encore après environ 18 s sur cette machine (lecture des passages sur le processeur) ; une question hors cours dont un mot apparaît dans les cours passe le filtre et compte sur le modèle, qui n'écrit pas toujours `[HORS COURS]` (T-113).
- **Statut** : acceptée (15/12/2026).

## ADR-027 — Formules dessinées par KaTeX dans une vue web verrouillée (T-061)

- **Contexte** : les réponses de l'assistant contiennent du LaTeX ($\sum$, $\varepsilon$, fractions…) affiché brut. Ketan a demandé le vrai rendu et accepté le téléchargement le 15/12/2026, après avoir vu tailles et licences.
- **Décision** :
  - dépendance `pyside6-webengine` (LGPL-3.0, tire `pyside6-addons`) ; KaTeX 0.19.1 (MIT) embarqué dans `src/aerostudy/assets/katex/`, aucune requête réseau ;
  - `ui/math_view.py` : QtWebEngine importé seulement à la première réponse qui contient une formule (`$…$`, `$$…$$`, `\(…\)`, `\[…\]`) ; pendant l'écriture de la réponse, la vue texte reste (rapide), la vue KaTeX la remplace une fois la réponse finie ; à défaut de QtWebEngine, retour au texte, journalisé ;
  - la réponse est du texte non fiable : Markdown sans HTML (`MarkdownNoHTML`), images retirées, formules échappées puis rendues par `katex.render` avec `trust: false` (pas de `\href`, `\url`, `\includegraphics`), `maxSize`/`maxExpand` limités, formules de plus de 2000 caractères laissées en texte ;
  - page verrouillée : Content-Security-Policy `default-src 'none'` (scripts, styles et polices seulement depuis les fichiers), intercepteur qui refuse toute requête hors du dossier KaTeX, aucune navigation (liens refusés), aucune fenêtre, pas de menu contextuel, profil hors ligne en mémoire (rien sur le disque) ;
  - `AA_ShareOpenGLContexts` posé avant la `QApplication` (application, captures, tests).
- **Mesures** : RAM mesurée le 15/12 (Noor arrêté, aucun modèle chargé) : à la première formule, le processus de l'appli passe de 49 à 243 Mo et un processus `QtWebEngineProcess` de 78 Mo s'ajoute, soit **≈ 270 Mo de plus** (plus que les ≈ 100 Mo annoncés à Ketan avant le téléchargement : ce chiffre-là venait d'un essai Noor). Le rendu prend moins d'une seconde après la fin de la réponse.
- **Limites** : la plateforme hors écran (CI, `scripts/screenshots.py` sans option) ne dessine pas les vues web : pour vérifier les formules à l'œil, `uv run python scripts/screenshots.py --native` (fenêtres réelles). Pendant que la réponse s'écrit, les formules restent en LaTeX. Les questions de l'étudiant ne sont pas dessinées.
- **Statut** : acceptée (15/12/2026).

## ADR-028 — Import des cours depuis Moodle par le service mobile officiel (T-114)

- **Contexte** : Ketan veut que l'application ait « tous les cours » de son Moodle d'école. Ce Moodle (public, vérifié sans connexion par `tool_mobile_get_public_config`) a le service mobile activé et se connecte uniquement par Office 365. AeroStudy ne doit jamais manipuler un mot de passe.
- **Décision** :
  - l'étudiant colle sa propre « clé de sécurité » (Moodle > Préférences > Clés de sécurité, clé « Moodle mobile web service ») : mêmes droits que l'appli Moodle, aucun mot de passe ;
  - client `integrations/moodle.py`, bibliothèque standard seulement (`urllib`) : `core_webservice_get_site_info`, `core_enrol_get_users_courses`, `core_course_get_contents`, puis `pluginfile.php` ;
  - sûreté : `https` obligatoire (http seulement sur 127.0.0.1 pour les tests) ; la clé n'est envoyée qu'à l'hôte tapé (fichier d'un autre hôte ignoré, redirection vers un autre hôte refusée) ; seuls les types importables par la bibliothèque, sous la limite de taille des Paramètres ; noms de fichiers nettoyés ; la clé n'apparaît dans aucun journal, aucun message d'erreur, aucun fichier en clair ;
  - la clé est gardée par `security/secrets.py` : chiffrée par Windows (DPAPI, `ctypes`, aucune dépendance) pour le compte de l'utilisateur, dans `secrets/` du dossier de données ; elle n'est enregistrée qu'après avoir été acceptée par Moodle ; « Oublier la clé » l'efface ; « Supprimer toutes mes données » l'efface aussi ;
  - `moodle.json` (sans secret) garde l'adresse, les cours cochés et la liste des fichiers déjà importés (adresse + date de modification) : une nouvelle synchronisation ne télécharge que ce qui est nouveau ou modifié ; un échec est retenté la fois suivante ;
  - les téléchargements vont dans `moodle-download/`, sont importés un par un par `Library.import_one` (mêmes contrôles qu'un import de dossier), puis effacés ; le rapport s'affiche comme un import de dossier ;
  - règle d'architecture : `integrations` peut importer `documents` (un import venu de l'extérieur finit dans la bibliothèque) ; écrit dans `ARCHITECTURE.md` et `tests/test_architecture.py`.
- **Correctifs du 16/12 (revue de sécurité automatique)** : la clé enregistrée n'est utilisée que pour l'adresse de Moodle qui l'a acceptée (`moodle.json`) ; toute erreur inattendue d'une requête devient une `MoodleError` sans le message d'origine (qui pouvait citer l'adresse avec la clé) ; une adresse de fichier hors RFC 3986 (espaces, retours à la ligne) est ignorée.
- **Limites** : pas de connexion Office 365 dans l'application (T-115) ; seuls les fichiers des activités Moodle (ressources, dossiers) sont importés, pas les pages web, forums ni devoirs ; la synchronisation se lance à la main (bouton « Moodle » de la Bibliothèque) ; testé contre un faux Moodle local seulement, pas encore contre le Moodle de l'école.
- **Statut** : acceptée (16/12/2026).

## ADR-029 — Filtre des passages de l’assistant (16/12/2026, T-113)

Avec bge-m3, au moins un passage du périmètre doit atteindre 0,50 ou atteindre 0,45 avec deux termes distincts de la question (un seul pour une question à terme unique). Conserver alors le classement et le contexte précédents. Les scores du corpus se recouvrent (0,484 contre 0,495), un seul seuil ne suffit pas. Repli inchangé sans score ou pour un modèle non étalonné. Risque de faux négatifs sur les paraphrases, à mesurer sur des cours réels.

## ADR-030 — Phase 3, lot 0 (16/12/2026)

Accord reçu pour les téléchargements. Pint 0.26.2 (352 ko) reçoit uniquement des symboles connus. Les moteurs précisent la grandeur SI attendue. Le domaine physique relève de chaque moteur. PyQtGraph 0.14.0 (1,92 Mo) réutilise NumPy et PySide6. Hypothesis 6.173.3 (environ 1 Mo, tests uniquement) contrôle les allers-retours. Les distributions Windows acceptent Python 3.12 et 3.13, essais locaux sur 3.13. Licences dans THIRD_PARTY_LICENSES.md.

Atelier autonome sans accès aux données étudiantes. Le widget de saisie affiche du LaTeX via la vue verrouillée ADR-027, sans exécuter le texte. Le lot A ajoutera la grammaire mathématique et les calculs. Le graphique accepte une série de couples finis avec unités explicites et exporte les points en CSV ou la vue en PNG.

## ADR-031 — Saisie du laboratoire Maths (T-064, 16/12/2026)

La saisie passe par une grammaire bornée qui produit un arbre et du LaTeX local. Aucun appel à eval, sympify ou parse_expr sur la saisie. Produits implicites et quotients ont la même priorité, de gauche à droite. Les puissances sont associées à droite et prioritaires sur le signe unaire. Une égalité au maximum. Variables latines simples, suites de deux ou trois lettres parmi xyzabctuv, pi et fonctions sin, cos, tan, exp, ln, sqrt. Limites de 512 caractères, 128 jetons, 32 niveaux de descente et 64 caractères par nombre.

SymPy 1.14.0 (6,3 Mo) et mpmath 1.3.0 (536 ko) installés après accord de Ketan. Roues Python 3 universelles, essais Windows sur 3.13. SymPy chargé au premier calcul dans une tâche de fond. Seuls les nombres validés sont transmis à Rational. Résultats intermédiaires bornés à 2 048 bits, puissance entière contrôlée avant calcul. Les expressions symboliques restent en aperçu et peuvent être copiées en LaTeX.

## ADR-032 — Équations et matrices du laboratoire Maths (T-065, 16/12/2026)

Réemploi de la grammaire ADR-031 pour chaque membre et coefficient. Les points-virgules séparent les lignes, les espaces séparent les coefficients entre crochets. Limites de 512 caractères au total et 128 jetons par expression. Les numérateurs et dénominateurs de coefficients sont limités à 64 bits avant réduction.

Pivot de Gauss-Jordan maison avec fractions exactes, conservation de chaque opération et instantané immuable. Systèmes linéaires jusqu’à 6 × 6, variables libres explicites, détection des contradictions. Les matrices carrées sont augmentées par l’identité pour obtenir l’inverse. Pour les matrices rectangulaires, seul le rang est calculé avec les étapes de réduction.

Racines quadratiques et spectre des matrices d’ordre 1 ou 2 via SymPy. Aux ordres 3 à 6, NumPy calcule le spectre approché (8 chiffres significatifs), signalé dans l’interface. Les opérations sur les lignes justifient la réduction, pas le spectre. Aucune nouvelle dépendance.

## ADR-033 — Analyse, phase 3, T-066 (16/12/2026)

Réemploi de la grammaire de T-064. L’arbre validé est converti en objets SymPy dans une tâche de fond. Pas de chaîne libre interprétée. Les champs sont limités à 128 caractères, les nombres à 12 caractères, les puissances explicites à des entiers de 1 à 8. Un budget conservateur avant développement limite les produits et puissances à un poids de 8 (chaque feuille vaut 1) et 128 termes estimés. Les dénominateurs variables et les fonctions imbriquées sont refusés.

La dérivation utilise SymPy. Les primitives utilisent une intégration par parties bornée pour un polynôme multiplié par sin, cos ou exp à argument affine. Les produits de puissances de sin(t) et cos(t) sans facteur polynomial utilisent la règle trigonométrique de SymPy. Intégrales doubles de polynômes en x puis y, bornes internes de degré maximal 2 en y. Circulation plane par substitution de x(t), y(t) dans P x′ + Q y′. Les composantes du champ sont de degré maximal 3 et chaque coordonnée du chemin admet au plus quatre termes développés. Les intégrales définies affichent une approximation de la forme exacte.

Équations linéaires normalisées à coefficients et forçage constants, conditions initiales en zéro. Coefficients et conditions initiales rationnels de valeur absolue ≤ 100. Limite |x| × max(1, |a|, √|b|) ≤ 20 avec b = 0 au premier ordre. Solution exacte par racines caractéristiques et solution numérique indépendante par RK4 à 1 024 pas. Pour une cible non nulle, 257 points affichés. Contrôle du point final par math.isclose (tolérances relative 1e-7 et absolue 1e-9), avec refus en cas de divergence. Aucune nouvelle dépendance.

## ADR-034 — Outils mathématiques, phase 3, T-067 (16/12/2026)

Accord reçu pour SciPy 1.18.1. Métadonnées PyPI vérifiées pour Windows x64, roues Python 3.12 et 3.13 d’environ 36,6 Mo chacune. NumPy 2.5.5 existant compatible. Licences des bibliothèques liées dans THIRD_PARTY_LICENSES.md. Imports à la demande dans les tâches de calcul.

- Les 22 opérations réemploient les formulaires de T-066 et la grammaire bornée ADR-033. Le symbole i désigne l’unité imaginaire dans les deux outils complexes. Degré de Taylor de 0 à 8. Sommes géométriques et valeurs de ζ aux entiers de 2 à 8. Résolution trigonométrique élémentaire sur [0, 2π[.
- Base orthonormée directe, rotations actives en radians, Rodrigues en 3D. Conventions cylindriques (ρ, φ, z) et sphériques (r, φ, θ), avec φ = atan2(y, x) et θ depuis +z. Refus de fixer un azimut arbitraire sur l’axe z.
- Optimisation unidimensionnelle sur intervalle fermé de polynômes rationnels de degré maximal 3. Comparaison exacte des points stationnaires et des bornes, puis recherche indépendante par scipy.optimize.minimize_scalar sur des intervalles contenant au plus un point stationnaire distinct. Retour d’un optimum en cas d’égalité.
- De 2 à 10 points rationnels ordonnés. Lagrange exact confronté à BarycentricInterpolator, spline naturelle exacte via dérivées secondes aux nœuds confrontée à CubicSpline. Tolérances relative 1e-8 et absolue 1e-9 pour le contrôle de la valeur demandée ou optimale. Les 201 points des tracés sont numériques. Pas d’extrapolation.

## ADR-035 — T-069, atmosphère et point de vol (16/12/2026)

Le §8.7 et la revue T-080 fixent une altitude géopotentielle de 0 à 20 000 m, g₀ = 9,80665 m/s², R = 287,053 J/(kg·K), γ = 1,4, T₀ = 288,15 K et p₀ = 101 325 Pa. La température décroît de 6,5 K/km jusqu’à 11 km. La couche isotherme au-dessus part de la pression calculée à 11 km sans arrondi intermédiaire. Les deux expressions de la pression proviennent de dp/dh = −ρg₀ et de p = ρRT. La vitesse du son vaut √(γRT). Pour la viscosité dynamique, μ = β T^(3/2)/(T+S) avec β = 1,458 × 10⁻⁶ en SI et S = 110,4 K ([U.S. Standard Atmosphere 1976, §1.3.11](https://www.ngdc.noaa.gov/stp/space-weather/online-publications/miscellaneous/us-standard-atmosphere-1976/us-standard-atmosphere_st76-1562_noaa.pdf#page=35)).

L’altitude suffit pour ISA. La vitesse vraie V donne q = ρV²/2 et M = V/a. Le nombre de Reynolds utilise la corde c via ρVc/μ. Pour les forces, la surface alaire S et les deux coefficients sans dimension doivent partager la même référence ([NASA Glenn, Lift Equation](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/lift-equation/)). L = q S CL et D = q S CD. Les coefficients sont fournis, sans correction implicite en fonction de M ou Re. Un CL négatif donne une portance signée. V et CD sont non négatifs, la corde et la surface strictement positives. La finesse vaut CL/CD si D est non nul. Sinon, le moteur renvoie None et l’écran explique pourquoi. Les résultats hors plage numérique sont refusés.

La masse intervient dans le palier de T-070. Elle n’est pas demandée pour ces calculs. Le formulaire de T-069 accepte les unités du lot 0, rappelle les hypothèses et affiche l’avertissement pédagogique dès l’ouverture. Aucun ajout de dépendance.

## ADR-036 — T-070, performances de vol et conventions de calcul (16/12/2026)

Le §8.7 impose la polaire, les performances et les cas de référence. Les conventions ci-dessous précisent le périmètre pédagogique de la première version. Le moteur réutilise `flight_point` (ADR-035) et g₀ = 9,80665 m/s². Unités SI, angles en radians et rapports sans dimension. L’interface convertit les degrés, les kW et les pourcentages. Aucun téléchargement supplémentaire.

- **Polaire et palier.** CD = CD₀ + k CL². CD₀ et k sont positifs. Pour la variante géométrique, k = 1/(π e A) avec A > 0 et 0 < e ≤ 1 dans cette version. En palier rectiligne uniforme, W = mg, CL = W/(qS), poussée = traînée, puissance = traînée × vitesse. La valeur de CL qui maximise CL/CD est min(√(CD₀/k), CLmax). Si la borne s’applique, le résultat est signalé au seuil de décrochage. Le point de vol de T-069 conserve son propre couple CL, CD. Voir [Harry Smith, Steady Level Flight](https://aircraftflightmechanics.com/Linearisation/AircraftPerformance/SteadyLevelFlight.html).
- **Montée et descente.** À vitesse vraie V constante, approximation de la traînée par celle du palier à même altitude et vitesse. Vz = (P propulsive utile − P requise)/W, γ = arcsin(Vz/V), pente affichée en pourcentage de distance horizontale, soit 100 tan γ. La limite choisie ici est |γ| ≤ 10° pour garder une faible variation de portance entre W et W cos γ (environ 1,52 % à 10°). Les deux bornes sont incluses avec une tolérance relative de 10⁻¹² sur le sinus. Voir [Harry Smith, Climbing Flight](https://www.aircraftflightmechanics.com/Linearisation/AircraftPerformance/ClimbingFlight.html).
- **Virage coordonné en palier sans vent.** Pour |φ| < 90°, n = 1/cos φ, rayon non signé R = V²/(g₀ |tan φ|), Vsφ = Vs √n. À inclinaison nulle, la trajectoire est une droite sans rayon fini. V inférieur à la vitesse de décrochage correspondant au facteur de charge est refusé pour tous les calculs utilisant le palier. Aucune vérification des limites structurelles ou propulsives. Voir [Virginia Tech, Turning Flight](https://archive.aoe.vt.edu/lutze/AOE3104/turningflight.pdf).
- **Équilibre longitudinal.** Foyer de l’avion complet assimilé au point neutre. Positions hG et hF en fractions de corde moyenne c vers l’arrière depuis le bord d’attaque, bornées à [0, 1] dans le formulaire et le moteur. Moment cabreur positif. Marge = hF − hG, CmG = CmF − CL × marge, MG = q S c CmG. Pour l’équilibre, ajouter −MG ou résoudre hG = hF − CmF/CL sans correction. Une solution hors corde est signalée. Sous l’hypothèse d’une pente de portance positive, une marge positive signifie stabilité statique, sans garantir MG nul. Les moments de poussée et les décalages verticaux sont négligés. Voir [Harry Smith, Longitudinal Stability](https://aircraftflightmechanics.com/Linearisation/StaticStability/LSS.html).


## ADR-037 — T-072, équilibre d’un solide (17/12/2026)

Le §8.8 demande de distinguer la vérification d’équilibre de la détermination des réactions. Les torseurs sont exprimés dans un repère orthonormé direct commun. L’automoment vaut R·M, soit la moitié du comoment avec soi-même. Pour une action et une vitesse, le comoment donne la puissance. Unités SI en interne.

Le PFS ramène les actions à l’origine et résout les six équations en fractions rationnelles sur les données décimales. Chaque composante cartésienne marquée est une inconnue indépendante. Une ligne contradictoire entraîne un refus, tout comme un rang inférieur au nombre d’inconnues. Un système plan peut avoir une solution unique avec moins de six inconnues. Le contrôle de stabilité géométrique des appuis relève de T-073. Les valeurs affichées sont arrondies, les réactions sont réinjectées avant arrondi.


## ADR-038 — T-073, poutre plane et conventions (17/12/2026)

Poutre horizontale unique, x croissant vers la droite. Réactions verticales des appuis simples, réactions horizontale et verticale des articulations, plus un couple aux encastrements. Les appuis sont bilatéraux. Le rang des réactions en statique plane doit valoir 3. Le degré de redondance est le nombre de composantes moins le rang. Refuser les mobilités même si les charges saisies sont équilibrées, puis refuser toute redondance. Réutiliser le PFS de T-072.

À gauche de la coupe, N = −ΣFx, T = ΣFy et M = −ΣM à la coupe, y vers le haut et couple positif antihoraire. Entre deux événements, T est affine et M quadratique, avec M′ = T. Inclure les deux limites des sauts et les zéros intérieurs de T dans les points candidats. Afficher le premier pic absolu signé de chaque effort. Limite de 24 éléments dans le formulaire, charges réparties uniformes verticales seulement.


## ADR-039 — T-076, continu établi (17/12/2026)

Analyse nodale modifiée en fractions rationnelles sur les données SI converties. Nœud 0 de référence. R, V et I linéaires indépendants, C ouvert, L et fil W de tension nulle. Courant de référence du premier nœud vers le second, puissance absorbée positive. Contrôler la connectivité au potentiel de référence sans les condensateurs et les sources de courant, détecter les courts-circuits et les cycles de contraintes de tension.

Une deuxième colonne du système annule les sources indépendantes et injecte 1 A de B vers A pour mesurer Rth. IN = Uth/Rth de A vers B si Rth est non nulle. Le port s’applique au réseau saisi entier. Limite de 32 branches et noms alphanumériques ASCII ou soulignés de 16 caractères au plus. La saisie graphique relève de T-078.


## ADR-040 — T-077, phaseurs et transfert en tension (17/12/2026)

Sources efficaces avec phase en degrés, convention exp(jωt). En régime sinusoïdal, seules les branches W sont assimilées à des fils. Les inductances et capacités ont les admittances 1/(jωL) et jωC. Résolution MNA complexe par NumPy. Refuser les systèmes de conditionnement excessif ou dont la plus petite valeur singulière tombe à 10⁻¹² de l’échelle des coefficients, y compris les annulations d’admittances à la résonance.

Pour un port de sortie, utiliser une seule tension d’excitation active et le rapport de la tension différentielle à cette excitation. Fréquence centrale de 10⁻⁶ à 10¹² Hz. Balayage à 40 intervalles par décade de f/100 à 100 f avec phase déroulée. Gain nul refusé sur l’échelle logarithmique. La fréquence propre de la paire LC idéale ne préjuge pas du maximum de gain du circuit.

## ADR-041 — T-077, transitoires et semi-conducteurs (17/12/2026)

Échelon idéal sur un circuit série au repos. Deux calculs en temps réduit, formule fermée et intégration SciPy DOP853 ou Radau pour ζ > 3. Refus si l’écart normalisé dépasse 10⁻⁷. Tracé limité à huit constantes de temps ou, en oscillatoire, huit périodes propres au plus. Domaine de simulation ζ ≤ 1 000.

En continu, explorer les états de quatre diodes au plus (81 combinaisons au pire). Une branche bloquée impose un courant nul, une branche passante impose sa tension de seuil. En inverse, seule la Zener peut conduire. Convention anode vers cathode, seuil direct Zener fixé à 0,7 V. À courant nul, retenir le blocage. Refuser les solutions ambiguës ou non déterminées, les équivalents linéaires et les phaseurs pour ce modèle.

## ADR-042 — T-078, grille et nœuds électriques (17/12/2026)

La grille relie les bornes A et B de chaque composant sur un axe. Les extrémités et les étiquettes créent des jonctions sur les fils. Un croisement sans point reste isolé. Les fils idéaux réunissent les points d’un même nœud avant calcul. Leur courant individuel n’est donc pas affiché. Une étiquette identique sur deux réseaux distincts est refusée sauf pour la masse 0. Un transfert explicite génère une copie indépendante au format de saisie de T-076 et T-077. La grille affiche le continu et un chemin fermé passant par la branche sélectionnée lorsqu’il existe.

## ADR-043 — Vérification locale par calcul (17/12/2026)

Le solveur recalcule chaque membre en arithmétique exacte après la réponse. Le badge reste lié à la sélection courante et ne persiste pas. Les chaînes incomplètes, unités, variables et approximations ne sont pas certifiées. Bornes de longueur et de complexité avant évaluation.

## ADR-044 — Révisions FSRS (17/12/2026)

[fsrs 6.3.4](https://pypi.org/project/fsrs/6.3.4/) sous licence MIT, roue Python de 23 ko, Python ≥ 3.10, compatible avec les versions visées 3.12 et 3.13. Installation Windows testée sous 3.13. Aucun optimiseur installé. La date UTC et l’identifiant sont explicites, la variation aléatoire des intervalles est désactivée. Le tri par échéance puis identifiant stabilise les égalités.

Migration additive 0008 validée par Ketan. État JSON de la carte, échéance indexée et note sont mis à jour en une transaction. Conservation locale des images en base pour inclure les cartes dans les sauvegardes. Rétention observée calculée sur les présentations après la première, succès pour les notes 2 à 4. Historique affiché limité aux 50 dernières notes.

## ADR-045 — Propositions de cartes et échange Anki (17/12/2026)

La migration 0009 ajoute une citation facultative à la carte, sans modifier son calendrier. La référence reprend le titre, la version, le repère de page ou de section et le numéro du document au moment de la génération. Elle survit au retrait du document. Le modèle local reçoit seulement l’extrait visible (3 000 caractères maximum) et ne choisit pas sa référence. L’utilisateur valide les propositions avant insertion transactionnelle.

[Format texte Anki](https://docs.ankiweb.net/importing/text-files.html) en UTF-8 avec deux champs, séparateur déclaré et HTML désactivé à l’export. À l’import les colonnes supplémentaires sont ignorées et tout reste en texte brut. Export vers un nouveau fichier uniquement. Aucun ajout de dépendance.

## ADR-046 — Fiches par extraction locale (17/12/2026)

La génération sélectionne les phrases du document avec des règles explicites, sans modèle externe. Synthèse limitée à deux phrases par unité, détail par lignes, filtres par mots-clés ou notation, tableau par unité. Chaque élément reprend son document versionné et sa page ou section en Markdown éditable. Le mode exemples traite les expressions numériques isolées avec le moteur exact de T-079, sans recopier de résultat supposé. Les conversions utilisent les symboles reconnus par le laboratoire. Une absence de correspondance conserve la fiche ouverte.

Migration additive 0010 pour les titres et contenus Markdown. Sauvegarde des modifications non vides avant de changer de fiche ou de quitter. Aperçu KaTeX sécurisé à la demande et carte mentale des titres. Les extraits et résultats restent modifiables, sans badge permanent.

## ADR-047 — Exports des fiches (17/12/2026)

Le PDF utilise une vue QtWebEngine isolée, le profil local de T-061 et la feuille de style d’impression A4. Les marges sont aussi fournies à QPageLayout pour conserver les numéros de page. Contrôle syntaxique KaTeX avant impression et attente des polices. La vérification syntaxique ne valide pas les résultats scientifiques.

Markdown UTF-8 restitue le texte source. Word transforme les titres, listes simples et tableaux à barres verticales et conserve le LaTeX éditable sans conversion en équations natives. Chaque export vise un fichier neuf, sans écrasement. Aucune nouvelle dépendance.

## ADR-048 — Exercices reproductibles (17/12/2026)

Générateur pseudo-aléatoire local par graine et chapitre, calculs hors du fil Qt. Évaluation sur un point avec conversion SI avant comparaison (tolérance relative 0,1 %, seuil absolu 1e-8), ou comparaison polynomiale par la grammaire bornée du laboratoire et SymPy. Une saisie non reconnue doit être corrigée. Deux indices progressifs et diagnostics pour les erreurs courantes. Pas de note persistée à ce stade.

## ADR-049 — Examens blancs locaux (18/12/2026)

Accord de Ketan pour le lot D et database. La migration 0011 sépare les analyses validées par empreinte des copies autonomes. Chaque réponse et déplacement est enregistré avec contrôle de version. Une échéance absolue maintient le décompte après fermeture avec l'horloge du poste. Les questions et valeurs moteur restent figées. La préparation est inaccessible pendant la composition.

## ADR-050 — Barème et révision des copies (18/12/2026)

Accord de Ketan pour le lot D et database. La migration 0012 rattache chaque auto-évaluation et date de révision à une question de la copie rendue. Numérique et QCM sont corrigés automatiquement. Une réponse vide vaut zéro. Une réponse ouverte renseignée exige une note de l'étudiant entre zéro et le maximum. L'avis local est facultatif et sans influence sur les points. La somme pondérée est ramenée sur 20, avec seuils indicatifs de 10 et 15 pour cette seule copie.

Après validation, dates de révision et cartes FSRS sont créées dans une seule transaction. Les cartes sont disponibles immédiatement. Le planning local groupe trois questions par jour par validation en attendant le calendrier de phase 5. La khôlle reprend une copie rendue avec une relance par question en cas d'erreur ou de réponse ouverte, sans modifier la note.

## ADR-051 — Estimation par chapitre, première tranche (18/12/2026)

Le §8.16 demande un oubli progressif sans imposer de constante. Choix initial réversible de 30 jours de demi-vie. Chaque réponse notée entre 0 et 1 reçoit un poids de 2 puissance (−âge en jours / 30). La moyenne pondérée est exprimée sur 100 sans arrondi d’affichage. La normalisation par la réponse la plus récente évite les divisions par zéro pour un historique ancien. Sans nouvelle réponse, la moyenne reste stable. Ce calcul estime la réussite observée, sans prédire la rétention.

Les compteurs bruts portent sur le chapitre demandé jusqu’à l’instant de référence inclus et sur les dernières 168 heures, borne basse exclue. Les dates doivent comporter un fuseau. Un historique vide donne une estimation absente. La collecte et la conversion des réponses restent à définir.

## ADR-052 — Maîtrise issue des rappels FSRS (19/12/2026)

Le chapitre d’un paquet a pour clé locale flashcards:deck:<id>. Le numéro reste stable lors d’un renommage. Cette identité vaut pour la durée de vie du paquet dans le profil courant. Ne pas rapprocher automatiquement des sources par leur seul libellé.

Comme pour la rétention, exclure la première présentation de chaque carte et convertir À revoir en 0, Difficile, Correct et Facile en 1. Chaque rappel enregistré compte une fois. Le calcul ADR-051 lit toutes les notes éligibles en UTC, indépendamment de la liste des 50 dernières notes. Aucun changement de planification FSRS ou de schéma.

## ADR-053 — Tentatives et exercices ciblés (19/12/2026)

Accord de Ketan pour la migration additive 0013. La table learning_attempts stocke le chapitre, le type, l’instant UTC, la fraction obtenue et le code d’erreur. Une nouvelle saisie corrigée crée une observation. Deux validations consécutives du même texte sur le même tirage comptent une seule fois. La comparaison à une suggestion IA est conservée sans note, hors des calculs. Le profil ne duplique pas le texte des réponses.

La remise crée une ligne par question dans la transaction de clôture. La correction automatique complète les lignes, puis l’auto-évaluation d’une réponse ouverte met à jour sa fraction sans modifier la date. Les copies antérieures à la migration ne sont pas antidatées. Même modèle moteur, même clé topic indépendamment du parcours. Les questions de cours restent groupées par copie et section pour éviter les rapprochements ambigus. Flashcards inchangées selon ADR-052.

Une erreur à la dernière tentative place le modèle dans les exercices à retravailler. Le motif dominant est le plus fréquent, avec priorité au plus récent en cas d’égalité. À partir de six réponses, comparaison des cinq dernières aux cinq précédentes disponibles. Les indicateurs restent descriptifs. Aucun prédicteur externe.

## ADR-054 — Moteur indicatif des moyennes (19/12/2026)

Le fichier grades/ipsa_s1.json contient la maquette de la [révision e771ae7](https://github.com/Ketan-070707/moyennes-auriga-ipsa/blob/e771ae7a18426f37de7b209e205b6c41f7929ffa/moyennes-auriga-ipsa.user.js). Aucune dépendance aux tests ou à Node à l’exécution. Le schéma 1 transporte des données et sélectionne un mode de rattachement intégré, sans exécuter des expressions fournies dans le JSON. Le mode exact reconnaît les codes et les noms non ambigus. Le mode ipsa_s1 reproduit les priorités du script, notamment pour le projet Python et le rejet du second semestre.

La pondération s’effectue par type, puis coefficient ECUE, puis ECTS des UE ayant une moyenne. Les moyennes restent non arrondies. Les coefficients nuls neutralisent une contribution. Les notes manquantes restent distinctes de zéro. Un type inconnu reçoit le poids 1 selon le script. Les calculs ne déterminent ni compensation, ni rattrapage, ni validation officielle.

## ADR-055 — Carnet local et hypothèses (19/12/2026)

Le service grades conserve dans le dossier du profil un carnet JSON versionné avec ses règles. Chaque modification validée écrit un fichier temporaire, synchronise et remplace le carnet. La version précédente est conservée dans grades.bak. Une modification externe détectée avant écriture bloque la sauvegarde. Ces deux fichiers sont distincts des sauvegardes de la base SQLite.

La première feuille XLSX doit contenir des valeurs sans formules. Le CSV est en UTF-8. Le JSON accepte une liste d’objets ou un champ notes. Taille maximale de 5 Mo, 64 colonnes et 5 000 lignes dans le carnet. La lecture se déroule dans une tâche de fond. La validation ajoute tout le lot après aperçu. Une nouvelle association de colonnes invalide l’aperçu précédent.

Les absences ne créent aucun zéro automatique. La projection ajoute les hypothèses aux notes réelles. La note nécessaire est le premier centième qui atteint la cible après une nouvelle épreuve, avec les coefficients actifs. La progression suit les évaluations réelles datées par matière et place les évaluations sans date en dernier. Aucune règle officielle de validation déduite.

## ADR-056 — Résumé pédagogique réservé à Ollama local (19/12/2026)

Le §8.16 prévoit un résumé court dans le contexte de l’assistant de cours. Le construire avec des libellés contrôlés et des agrégats, sans champ libre. Utiliser uniquement la place restante après les passages et l’historique, avec une limite de 480 caractères. Garder le texte hors de la recherche, des messages persistés et de l’interface générique des fournisseurs.

Une adresse de boucle locale seule ne suffit pas. Pour chaque question éligible, vérifier la référence explicite `:local` sur `/api/show` avec une adresse de boucle numérique fixe. Exiger un format GGUF et une architecture renseignée, refuser les modèles cloud ou les marqueurs distants. Utiliser la même adresse et la même référence pour `/api/chat`. Si le contrôle échoue, omettre le résumé. Ne jamais le rejouer sur une autre cible. Voir le [routage Ollama](https://github.com/ollama/ollama/blob/main/server/routes.go). Cette décision suppose un serveur Ollama local de confiance. Les fournisseurs de la phase 6 restent exclus.

## ADR-057 — Fournisseurs facultatifs et clés Windows (19/12/2026)

T-098 reprend les principes de Noor (MIT, dd47915, core/credentials.py et tests/fake_openai.py recensés en ADR-006). Implémentation indépendante dans security/credentials.py pour isoler les clés du stockage Moodle par DPAPI. Service AeroStudy, comptes openai et anthropic. Choix explicite du backend WinVaultKeyring, persistance limitée au PC, aucune solution de repli sur fichier. Vérifier l’écriture et la suppression. Les clés Windows sont communes aux dossiers de données du même compte, leur suppression est donc distincte et confirmée.

keyring 25.7.0 pour Windows, roue de 39 160 octets. Environ 570 Kio installés avec les cinq dépendances supplémentaires selon leurs métadonnées. Versions compatibles Python 3.12 et 3.13 d’après les métadonnées, exécution locale sous 3.13. Licences dans THIRD_PARTY_LICENSES.md.

Après consultation des SDK [OpenAI](https://pypi.org/project/openai/) et [Anthropic](https://pypi.org/project/anthropic/), utilisation de HTTPS et des événements SSE de la bibliothèque standard comme pour le transport d’Ollama. Aucun SDK supplémentaire, nouvelle tentative, redirection ou modèle imposé. [OpenAI Responses](https://developers.openai.com/api/docs/guides/streaming-responses) avec store désactivé et [Anthropic Messages](https://platform.claude.com/docs/en/build-with-claude/streaming) version 2026-10-21. Les identifiants sont fournis par les catalogues [OpenAI](https://developers.openai.com/api/reference/resources/models/methods/list/) et [Anthropic](https://platform.claude.com/docs/en/api/models/list). Les embeddings et le résumé pédagogique restent locaux.

Aucun fournisseur en ligne n’est raccordé au routage de l’application. Sans autorisation, même une liste de modèles est refusée avant la lecture de la clé. Le point de contrôle reçoit le fournisseur, le modèle, les messages et les options. T-099 et T-100 devront assurer le budget et le consentement avant toute activation et gérer la facturation des interruptions. Les tests injectent un transport en mémoire.

## ADR-058 — Plafonds locaux et réservations des API (19/12/2026)

T-099, §8.5. Principe de Noor décrit en ADR-006 (core/costs.py et assets/pricing.json, MIT). Implémentation indépendante. Tarifs texte standard en centimes USD par million de jetons, vérifiés le 19/12/2026 auprès d’[OpenAI](https://developers.openai.com/api/docs/pricing/) et d’[Anthropic](https://platform.claude.com/docs/en/about-claude/pricing). Entrée et sortie courtes puis longues, seuil OpenAI de 272 000 jetons en entrée. Les modèles inconnus utilisent séparément les deux maxima de toute la table, contextes longs compris. Aucun rabais de cache appliqué. Réviser régulièrement ces tarifs, hors taxes, outils et services prioritaires.

Plafonds par dossier communs aux deux fournisseurs, nuls initialement. Journal local indépendant des restaurations SQLite, comme le carnet et le planning. Écriture atomique sous verrou interprocessus, contrôle de version et de structure. Comptabilité entière en millionièmes de centime. Réserver avant HTTP un jeton par octet JSON plus 256 jetons et 32 par message, et toute la sortie autorisée. Refuser tout dépassement des plafonds à la réservation. Sans compteur fiable, maintenir la retenue sur le jour et le mois locaux de départ. Avec compteurs, remplacer une seule fois la retenue par le coût calculé. Aucun contenu, clé ou nom de modèle dans le journal. Ce contrôle porte sur les estimations de cette application et ne garantit pas la facture du fournisseur. Les autres applications, les modifications du fichier et les changements de prix restent hors de son contrôle.

## ADR-059 — Accord pour un seul corps de requête (19/12/2026)

Le choix du fournisseur et du modèle vaut pour une question. Le client prépare une seule fois les octets JSON en UTF-8 après sélection des passages et de l’historique. La fenêtre affiche ces octets décodés en texte brut, la destination et la réservation estimée. La clé reste hors du corps et de l’aperçu. Le refus et la fermeture ne déclenchent ni lecture de clé, ni réservation, ni envoi. Après accord, le budget est contrôlé à nouveau à la réservation. L’accord ne se conserve pas. Le résumé du profil reste réservé au traitement local vérifié. Le coût affiché dépend du barème local et ne garantit pas la facture du fournisseur.

## ADR-060 — Voix locale facultative (19/12/2026)

WinRT pour la lecture et option uv voice pour la dictée. faster-whisper 1.2.1, CTranslate2 4.9.3 et huggingface-hub 0.36.2. Roues Windows résolues pour 3.12 et installation testée sous 3.13. Environ 205 Mio pour les six principales dépendances installées. Aucune dépendance GPU. Modèles multilingues Systran hors dépôt, révisions et empreintes fixées dans scripts/install_voice_model.py. Chargement CPU int8 sur quatre threads à la demande dans une tâche de fond. Aucun téléchargement implicite. Tiny en tête de liste pour sa latence, les deux tailles restent sélectionnables. Mesures dans TEST_REPORT. Micro désactivé par défaut, raccourci global réservé pendant l’écoute seulement. Aucune question envoyée automatiquement. La lecture ordinaire laisse le micro fermé. Le mode avec micro exige une confirmation distincte. Silero VAD analyse des fenêtres glissantes dans une tâche de fond unique, sans transcription, avec une seule fenêtre en attente. Un casque limite les déclenchements par la synthèse.
