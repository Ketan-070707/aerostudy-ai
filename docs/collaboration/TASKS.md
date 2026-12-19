# Tâches

> Backlog des phases 1 à 7, rédigé en phase 0 (14/12/2026) à partir de `docs/SPEC.md`.
> Une tâche = un résultat vérifiable. Les `TODO` du code citent l'identifiant de leur tâche : `# TODO(T-042): ...`.
> Une tâche ne passe à `terminé` que si son critère de fin est vérifié (et, pour une fonctionnalité, si la Définition de terminé de `CLAUDE.md` est respectée).

États : `à faire` · `en cours (Claude Code)` · `en cours (ChatGPT)` · `en revue` · `terminé` · `bloqué`
Assigné : `Claude Code` · `ChatGPT` · `Ketan`
Priorité : `P1` indispensable à la v1 de la phase · `P2` attendu dans la phase · `P3` si le temps le permet (sinon reporté avec une nouvelle tâche)

## Phase 0 — Inspection et architecture

| ID | Phase | Module | Tâche | Priorité | Assigné | État | Critère de fin |
|---|---|---|---|---|---|---|---|
| T-001 | 0 | — | Inspecter l'environnement Windows (Python, Git, Ollama, Tesseract, RAM, disque, OneDrive) | P1 | Claude Code | terminé | Rapport dans le plan de phase 0 (14/12/2026) |
| T-002 | 0 | — | Inspecter `noor-local` et `moyennes-auriga-ipsa` en lecture seule | P1 | Claude Code | terminé | ADR-006 et section NOTES du plan |
| T-003 | 0 | — | Vérifier les décisions de `SPEC.md` §5 et les licences de §6 | P1 | Claude Code | terminé | ADR-002 à ADR-012 acceptées par Ketan |
| T-004 | 0 | — | Choisir la licence du projet | P1 | Ketan | terminé | MIT (ADR-005), fichier `LICENSE` |
| T-005 | 0 | — | Initialiser le dépôt, `pyproject.toml`, arborescence, CI | P1 | Claude Code | terminé | ruff, pyright et pytest passent en local (voir `TEST_REPORT.md`) |
| T-006 | 0 | — | Rédiger `docs/ARCHITECTURE.md` et le backlog des phases 1 à 7 | P1 | Claude Code | en revue | Backlog validé par Ketan |

## Phase 1 — Socle (lots A1, A2, B1, B2, C1, C2, D)

| ID | Phase | Module | Tâche | Priorité | Assigné | État | Critère de fin |
|---|---|---|---|---|---|---|---|
| T-007 | 1-A1 | SOC | `core.paths` : `%APPDATA%\AeroStudy`, `AEROSTUDY_DATA_DIR`, dossiers créés à la demande (repris de Noor, ADR-006) | P1 | Claude Code | terminé | Tests : surcharge, chemins avec espaces et accents |
| T-008 | 1-A1 | SOC | `core.config` : configuration typée, persistante (JSON UTF-8), écriture atomique, copie gardée si fichier corrompu, réinitialisation par section | P1 | Claude Code | terminé | Tests : aller-retour, fichier corrompu, réinitialisation |
| T-009 | 1-A1 | SOC | `core.logging` : rotation dans `logs\`, `crash.log` (exceptions Python, threads et messages Qt). Fait : fichier, rotation, `crash.log`, masquage des secrets, `log_qt_message`. Branché sur `qInstallMessageHandler` au lot B1 ; jamais de secret journalisé | P1 | Claude Code | terminé | Tests : rotation, exception non rattrapée écrite dans `crash.log` |
| T-010 | 1-A1 | SOC | Test d'architecture : sens des dépendances de `docs/ARCHITECTURE.md` §3 vérifié par analyse des imports | P1 | Claude Code | terminé | Test qui échoue si un moteur importe Qt ou `ai` |
| T-011 | 1-A1 | SOC | `core.i18n` : `fr.json` / `en.json`, repli sur la clé, test des clés identiques et des paramètres `{nom}` cohérents | P1 | Claude Code | terminé | Test des clés fr/en |
| T-012 | 1-A1 | SOC | `core.tasks` : service de tâches de fond (progression, annulation coopérative, erreurs remontées, pas de blocage du thread UI) | P1 | Claude Code | terminé | Tests : annulation < 1 s, erreur propagée, progression |
| T-013 | 1-A1 | SOC | `core.events` : bus d'événements simple et typé | P2 | Claude Code | terminé | Tests d'abonnement / désabonnement |
| T-014 | 1-A1 | SOC | `core.errors` : hiérarchie `AeroStudyError` avec message utilisateur i18n | P1 | Claude Code | terminé | Utilisée par T-007 à T-012 |
| T-015 | 1-A2 | SOC | `database` : moteur SQLAlchemy 2, SQLite WAL, clés étrangères actives, session par unité de travail | P1 | Claude Code | terminé | Test : `PRAGMA journal_mode` = wal |
| T-016 | 1-A2 | SOC | Alembic : configuration embarquée, première migration (réglages, journal des sauvegardes) | P1 | Claude Code | terminé | Tests : base vide → tête ; montée depuis la révision précédente |
| T-017 | 1-A2 | SECU | Sauvegarde automatique avant migration + sauvegardes régulières avec rotation + restauration | P1 | Claude Code | terminé | Tests : sauvegarde avant migration, rotation, restauration identique |
| T-018 | 1-A1 | SOC | `app` : démarrage, assemblage des services, fermeture propre (tâches annulées, base fermée) | P1 | Claude Code | terminé | Test de démarrage / arrêt sans fenêtre |
| T-019 | 1-B1 | SOC | Thème : jetons de `docs/design/README.md` → QSS clair et sombre, « suivre Windows », « Réduire les animations », changement sans redémarrage | P1 | Claude Code | terminé | Test pytest-qt du changement de thème ; captures |
| T-020 | 1-B1 | SOC | Police Inter et icônes Lucide embarquées avec leurs fichiers de licence | P1 | Claude Code | terminé | Police chargée (test) ; licences dans `assets/` |
| T-021 | 1-B1 | SOC | Fenêtre principale qui mémorise taille, position, écran et état de la barre latérale | P1 | Claude Code | terminé | Test : fermer / rouvrir restaure l'état |
| T-022 | 1-B1 | SOC | Barre latérale rétractable animée (Ctrl+B), groupes §7.1, **seuls les écrans existants**, carte profil | P1 | Claude Code | terminé | Test pytest-qt du repli ; captures |
| T-023 | 1-B1 | SOC | En-tête d'écran + badge d'état IA réel (vérification asynchrone d'Ollama) | P1 | Claude Code | terminé | Tests avec faux Ollama : actif, arrêté, sans modèle |
| T-024 | 1-B1 | SOC | `scripts/screenshots.py` : chaque écran, clair et sombre, 1280×800 et 1920×1080, dans `screenshots/` | P1 | Claude Code | terminé | PNG produits et vérifiés à l'œil |
| T-025 | 1-B1 | SOC | Premiers tests pytest-qt (fixture `qtbot`, mode offscreen en CI) | P1 | Claude Code | terminé | Tests verts en local et en CI |
| T-026 | 1-B2 | SOC | Onglets de travail (Ctrl+T, Ctrl+W). Fait : `ui/tabs.py` testé, **caché** (choix de Ketan) ; Ctrl+T/W réservés. Reste : l'afficher et brancher les raccourcis avec la bibliothèque (phase 2) | P2 | Claude Code | en cours (reste phase 2) | Tests pytest-qt |
| T-027 | 1-B2 | SOC | Toasts et centre de notifications | P1 | Claude Code | terminé | Tests pytest-qt ; captures |
| T-028 | 1-B2 | SOC | Palette Ctrl+K (écrans et réglages) | P1 | Claude Code | terminé | Test : recherche puis ouverture d'un écran |
| T-029 | 1-B2 | SOC | Registre de raccourcis modifiables (§7.3), conflits détectés. Fait : `core/shortcuts.py` (persistance, conflits, F1). Écran de modification fait au lot C1 (Paramètres > Raccourcis) | P2 | Claude Code | terminé | Tests : modification persistante, conflit refusé |
| T-030 | 1-B2 | SOC | Composants réutilisables documentés : carte, carte KPI, badge, barre de progression, champ, boutons, état vide, menus contextuels | P1 | Claude Code | terminé | Page de démonstration capturée en clair et sombre |
| T-031 | 1-C1 | DASH | Vue d'ensemble minimale et honnête : salutation, date, état des services, actions réellement disponibles, aucun chiffre sans données | P1 | Claude Code | terminé | Captures ; test : aucun KPI affiché sans données |
| T-032 | 1-C1 | SOC | Paramètres : général, apparence, IA (modèle parmi ceux installés), confidentialité, données et sauvegardes, raccourcis ; réinitialisation par section | P1 | Claude Code | terminé | Tests de persistance ; captures |
| T-033 | 1-C1 | SOC | Assistant de premier démarrage : langue, thème, prénom, année et filière, détection d'Ollama et de Tesseract | P1 | Claude Code | terminé | Test pytest-qt du parcours complet |
| T-034 | 1-C2 | SECU | Écran Confidentialité : données stockées, où, traitements, ce qui peut sortir de la machine | P1 | Claude Code | terminé | Captures ; textes fr/en |
| T-035 | 1-C2 | SECU | Export ZIP de toutes les données ; suppression complète avec confirmation | P1 | Claude Code | terminé | Tests : archive complète ; dossier vide après suppression confirmée |
| T-036 | 1-C2 | PERF | Écran Diagnostic minimal : RAM / CPU de l'app, taille des données, Ollama, Tesseract, versions | P1 | Claude Code | terminé | Captures ; tests avec services absents |
| T-037 | 1-D | INST | `installer/install.ps1` + `Installer_AeroStudy.bat` : `py -3.13` explicite, venv, dépendances figées, raccourcis, données conservées | P1 | Claude Code | terminé | Installation depuis un clone neuf, lancement par le raccourci sans console |
| T-038 | 1-D | INST | `Demarrer_`, `Desinstaller_` (conserve les données sauf choix confirmé), `Diagnostic_AeroStudy.bat` (sans secret) | P1 | Claude Code | terminé | Essais réels notés dans `TEST_REPORT.md` |
| T-039 | 1-D | INST | Icône dessinée en SVG par le projet, convertie en `.ico` par un script | P2 | Claude Code | en revue | Icône visible sur le raccourci |
| T-040 | 1-D | PERF | Mesurer temps de démarrage et RAM au repos (en précisant si Noor tourne) | P1 | Claude Code | terminé | Mesures datées dans `TEST_REPORT.md` |
| T-041 | 1-D | — | Compléter la section « Commandes » de `CLAUDE.md` ; export `requirements.txt` depuis `uv.lock` | P1 | Claude Code | terminé | Commandes exécutées avec succès |
| T-042 | 1 | — | Valider le thème clair (jetons proposés) sur captures | P2 | Ketan | à faire | Avis de Ketan noté dans `HANDOFF.md` |

## Phase 2 — Bibliothèque et assistant

| ID | Phase | Module | Tâche | Priorité | Assigné | État | Critère de fin |
|---|---|---|---|---|---|---|---|
| T-043 | 2 | — | Installer Tesseract (+ `fra`) et télécharger les modèles d'embedding (commandes redonnées par Claude Code) | P1 | Ketan | fait (14/12/2026 : Tesseract 5.5.3 avec `fra` dans `C:\Program Files\Tesseract-OCR`, hors PATH ; `bge-m3` et `qwen3-embedding:0.6b` dans `ollama list`) | `tesseract --list-langs` contient `fra` ; `ollama list` |
| T-044 | 2 | PROV | Interface `Provider` + `FakeProvider` déterministe | P1 | Claude Code | **fait** (lot 2-E, ADR-025) : `ai/providers/base.py`, `tests/ai/fake_provider.py` | Tests |
| T-045 | 2 | PROV | `OllamaProvider` repris de Noor (ADR-006) : modèles, streaming annulable, embeddings, erreurs claires ; faux Ollama HTTP | P1 | Claude Code | **fait** (lot 2-E, ADR-025) : streaming, Stop par fermeture de la connexion (6 ms mesurés), réflexion masquée, erreurs expliquées, téléchargement confirmé, faux Ollama HTTP (`tests/ai/fake_ollama.py`) | Tests avec faux serveur ; Stop < 1 s |
| T-046 | 2 | PROV | Règles de cohabitation avec Noor (ADR-008) + mesure réelle d'alternance Noor / AeroStudy | P1 | Claude Code | en cours (lot 2-E) : règles appliquées et testées avec le faux Ollama ; reste la mesure réelle **Noor lancé** (`scripts/measure_chat.py`), à faire quand Ketan lance Noor | Tests ; mesure notée (Noor lancé) |
| T-047 | 2 | RAG | Mesurer `qwen3-embedding:0.6b` puis `bge-m3` (rappel à 5, temps, RAM) et choisir | P1 | Claude Code | **fait** (lot 2-D, ADR-024) : `bge-m3` suggéré | Mesures dans `TEST_REPORT.md` ; ADR mis à jour |
| T-048 | 2 | BIB | Import fichiers et dossiers (glisser-déposer, récursif), copie intacte, SHA-256, doublons, versions | P1 | Claude Code | fait (lots 2-B1, 2-B2, 2-C) : service complet et écran Bibliothèque (boutons, glisser-déposer de fichiers et dossiers, progression, annulation, rapport, reprise au démarrage) | Tests ; 50 fichiers sans figer l'UI |
| T-049 | 2 | SECU | Vérification du type réel, taille maximale, archives Office bornées, aucune macro | P1 | Claude Code | fait (lot 2-B1 ; taille maximale à exposer dans Paramètres au lot C) | Tests avec fichiers piégés |
| T-050 | 2 | BIB | Extraction par unité de référence (page, diapo, feuille, section) : PDF, DOCX, PPTX, XLSX, TXT, MD | P1 | Claude Code | fait pour le texte (lot 2-B1) : PDF, DOCX, PPTX, XLSX, TXT, MD ; les scans attendent l'OCR (T-052) | Chaque passage connaît document et page (tests) |
| T-051 | 2 | BIB | Tableaux (pdfplumber, docx, xlsx) et chapitres (signets, titres, styles) | P2 | Claude Code | fait (lot 2-B2) : tableaux PDF (pdfplumber), Word et PowerPoint ; chapitres par signets PDF ou titres numérotés, titres Word de niveau 1, titres de diapositives, titre Markdown | Tests sur documents fictifs |
| T-052 | 2 | BIB | OCR Tesseract `fra+eng` avec indice de confiance ; repérage des zones mathématiques | P2 | Claude Code | fait (lot 2-B2) : OCR `fra+eng` à l'import et en différé, confiance par unité ; zones mathématiques repérées (LaTeX existant et formules imprimées) ; tests réels sautés sans Tesseract | Tests (sautés proprement si Tesseract absent) |
| T-053 | 2 | BIB | Métadonnées et classement proposé (matière, type, chapitre), toujours modifiable | P2 | Claude Code | fait (lot 2-C) : matière, type, chapitre proposés par règles (nom, dossiers sous le dossier personnel, première page), affichés comme proposition jusqu'à validation ; date et favori ; une nouvelle version garde le classement validé | Tests des règles |
| T-054 | 2 | BIB | Aperçu PDF (QtPdf), images, texte, Markdown ; Office = texte extrait + ouvrir dans l'appli | P1 | Claude Code | fait (lot 2-C) : pages PDF rendues par pypdfium2 (pas QtPdf, ADR-022), images, texte, Markdown (liens jamais suivis), Office = texte extrait + ouverture d'une copie en lecture seule | Captures |
| T-055 | 2 | BIB | Annotations et surlignage stockés en base | P3 | Claude Code | **fait** (lot 2-C2, ADR-023) : surlignage à la souris sur les pages PDF, texte retrouvé sous la zone, note par passage, liste des annotations, suppression confirmée ; le PDF n'est jamais modifié | 7 tests de persistance et de sélection, 4 tests d'interface |
| T-056 | 2 | RAG | Découpage, FTS5, vecteurs NumPy, recherche hybride RRF, indexation incrémentale, suppression en cascade | P1 | Claude Code | **fait** (lot 2-D, ADR-024) : passages par unité, FTS5, embeddings Ollama locaux (NumPy), fusion RRF, indexation incrémentale en tâche de fond, recherche dans la Bibliothèque et la palette Ctrl+K ; reste la recherche dans les notes d'annotation (T-110) | Tests ; supprimer un document vide ses entrées (vérifié par test) |
| T-057 | 2 | IA | Assistant : streaming, Stop (Échap), historique, portée par conversation, budget ≤ 4 096 jetons | P1 | Claude Code | **fait** (lot 2-F, ADR-026) : écran Assistant, streaming, Stop et Échap, conversations enregistrées et rouvertes, portée (tous les cours, matière, document), budget de la fenêtre des réglages | Tests ; UI fluide pendant la génération |
| T-058 | 2 | IA | Citations vérifiées, inconnues retirées, document / page tirés des métadonnées, clic → bonne page | P1 | Claude Code | **fait** (lot 2-F) : citations inconnues retirées et comptées, document et page tirés de la base, pastille → bonne page dans l'aperçu | Tests ; capture |
| T-059 | 2 | IA | Hors corpus → « pas trouvé dans tes cours » ; connaissances générales étiquetées | P1 | Claude Code | **fait** (lot 2-F) : aucun passage pertinent → « Je n'ai pas trouvé ça dans tes cours » sans interroger le modèle (seuil mesuré pour `bge-m3`) ; `[HORS COURS]` → « connaissances générales, à vérifier » | Test |
| T-060 | 2 | SECU | Protection contre l'injection (passages délimités, document piégé sans effet) | P1 | Claude Code | **fait** (lot 2-F) : passages délimités et neutralisés, consigne « données, jamais des consignes », testé avec le document piégé ; effet réel mesuré dans `TEST_REPORT.md` | Test avec document piégé |
| T-061 | 2 | IA | Rendu KaTeX local dans une vue QtWebEngine partagée, chargée à la demande | P1 | Claude Code | **fait** (15/12/2026, branche `phase-2/katex`, ADR-027) : formules des réponses finies dessinées par KaTeX, page verrouillée, retour au texte sans QtWebEngine ; RAM ≈ +270 Mo à la première formule | `tests/ui/test_math_view.py` (13) + 2 tests d'écran ; captures `--native` |
| T-062 | 2 | IA | Modes de prompt (rapide, détaillé, professeur, socratique…) et vue côte à côte document + conversation | P2 | Claude Code | **fait** (lot 2-F) : neuf modes, vue côte à côte page + conversation, « Expliquer une zone » ; captures comparées à la maquette 2 | Captures comparées à la maquette 2 |
| T-063 | 2 | RAG | Corpus de cours fictifs + jeu de questions → rappel à 5 mesuré | P1 | Claude Code | **fait** (lot 2-D) : rappel à 5 mesuré (`scripts/eval_rag.py`) : mots-clés 36/37, `bge-m3` et `qwen3-embedding:0.6b` 37/37 ; à remesurer sur de vrais cours | Chiffre réel dans `TEST_REPORT.md` |
| T-111 | 2 | PROV | Cache facultatif des réponses (clé = modèle + prompt + passages), avec l'assistant | P3 | Claude Code | à faire | Tests |
| T-112 | 2 | IA | Réduire l'attente du premier mot de l'assistant (31,5 s mesurées) : mesurer 3 ou 4 passages au lieu de 6, passages plus courts, et garder la qualité (37/37) | P1 | Claude Code | **fait** (15/12, ADR-026) : 3 passages + rappel de citation : 37/37 gardé, premier mot 31,5 s → 18,0 s, réponse 40,5 s → 27,6 s (Noor arrêté) ; pistes suivantes : passages plus courts, cache de préfixe | `scripts/eval_assistant.py` avant/après, Noor noté |
| T-113 | 2 | IA | Questions hors cours trouvées par un mot isolé (h02, h05, h06) : exiger plus qu'un mot en commun ou une similarité minimale même pour les mots-clés, sans perdre de questions des cours | P2 | ChatGPT | terminé | `scripts/eval_rag.py` + `eval_assistant.py` |
| T-114 | 2 | Intégrations | Import des cours depuis Moodle (service mobile officiel, clé de l'étudiant chiffrée par Windows, synchronisation des fichiers nouveaux ou modifiés) | P1 | Claude Code | **fait** (16/12/2026, branche `phase-2/moodle`, ADR-028) ; reste l'essai par Ketan sur le vrai Moodle de l'école | `tests/integrations/test_moodle.py` (26), `tests/security/test_secrets.py` (9), `tests/ui/test_moodle_dialog.py` (6) |
| T-116 | 2 | SECU | B-004 chemins SQLite | P1 | ChatGPT | terminé | Sauvegarde et restauration |
| T-115 | 3 | Intégrations | Moodle : connexion Office 365 dans une fenêtre (comme l'appli mobile) si la page « Clés de sécurité » n'affiche pas la clé ; pages et dossiers Moodle (modules `page`, `folder` déjà couverts s'ils contiennent des fichiers) ; synchronisation au démarrage, seulement si Ketan l'active | P2 | — | à faire, seulement si le besoin est confirmé par l'essai | — |
| T-110 | 2 | RAG | Recherche dans les notes et citations des annotations PDF ; surlignage du passage trouvé dans la page | P3 | Claude Code | à faire | Tests ; capture |

## Phase 3 — Moteurs scientifiques et laboratoires

| ID | Phase | Module | Tâche | Priorité | Assigné | État | Critère de fin |
|---|---|---|---|---|---|---|---|
| T-117 | 3 | Lot 0 | Conversions SI, graphique interactif, saisie LaTeX avec aperçu | P1 | ChatGPT | terminé | Tests et captures |
| T-064 | 3 | MATH | Analyse des expressions (multiplication implicite) et aperçu LaTeX | P1 | ChatGPT | terminé | Tests, références §8.6 |
| T-065 | 3 | MATH | Équations, systèmes, pivot de Gauss avec étapes (rationnels exacts), matrices | P1 | ChatGPT | terminé | Références §8.6 |
| T-066 | 3 | MATH | Dérivées, primitives, intégrales (simples, doubles, curvilignes), EDO ordre 1 et 2 | P1 | ChatGPT | terminé | Références §8.6 |
| T-067 | 3 | MATH | Complexes, séries, trigonométrie, analyse vectorielle, changements de repère, optimisation, interpolation | P2 | ChatGPT | terminé | Tests + hypothesis |
| T-118 | 3 | MATH | Suite de T-067 : étendre la résolution trigonométrique aux arguments affines et l’optimisation aux fonctions non polynomiales en distinguant optimum local et global | P3 | — | à faire | Domaines affichés, cas à extrema multiples et contrôle indépendant |
| T-068 | 3 | MATH | Écran Maths : saisie, palette de symboles, graphiques 2D | P1 | ChatGPT | terminé | Tests pytest-qt ; captures |
| T-069 | 3 | AERO | ISA 0-20 km, Sutherland, pression dynamique, portance, traînée, Mach, Reynolds | P1 | ChatGPT | terminé | Références §8.7 |
| T-070 | 3 | AERO | Polaire, vol en palier, montée, virage, équilibre longitudinal | P1 | ChatGPT | terminé | Références §8.7 |
| T-071 | 3 | AERO | Laboratoire aéro : graphiques interactifs, export PNG / CSV, avions fictifs et réels sourcés, bandeau « non certifié » | P1 | ChatGPT | terminé | Captures comparées à la maquette 3 |
| T-072 | 3 | MECA | Torseurs (somme, transport, comoment, automoment) et PFS | P1 | ChatGPT | terminé | Tests |
| T-073 | 3 | MECA | Poutres isostatiques 2D : réactions, N, T, M, maxima ; hyperstatisme et mécanismes refusés | P1 | ChatGPT | terminé | Références §8.8 |
| T-074 | 3 | MECA | Sections et contraintes (traction, cisaillement, flexion, torsion) | P1 | ChatGPT | terminé | Références §8.8 |
| T-075 | 3 | MECA | Éditeur graphique de poutre (annuler / rétablir, saisie au clavier) | P1 | ChatGPT | terminé | Captures comparées à la maquette 4 |
| T-076 | 3 | ELEC | Solveur MNA continu, Thévenin / Norton, vérifications de circuits invalides | P1 | ChatGPT | terminé | Références §8.9 |
| T-077 | 3 | ELEC | Phaseurs, Bode, transitoires RC / RL / RLC, diodes et Zener | P2 | ChatGPT | terminé | Références §8.9 |
| T-078 | 3 | ELEC | Éditeur de circuit sur grille | P1 | ChatGPT | terminé | Tests pytest-qt ; captures |
| T-079 | 3 | IA | Bouton « Vérifier avec le solveur » ; badge « Vérifié » seulement si recalculé | P2 | ChatGPT | terminé | Tests |
| T-080 | 3 | — | Second avis indépendant sur les formules et valeurs de référence | P2 | ChatGPT | terminé | Remarques notées dans `HANDOFF.md` |

## Phase 4 — Apprentissage

| ID | Phase | Module | Tâche | Priorité | Assigné | État | Critère de fin |
|---|---|---|---|---|---|---|---|
| T-081 | 4 | FLASH | Paquets, types de cartes, révision FSRS (Espace, 1-4), statistiques | P1 | ChatGPT | terminé | Ordonnancement identique à entrées égales (test) ; maquette 5 |
| T-082 | 4 | FLASH | Génération de cartes depuis un document (proposées, validées, sourcées) ; import / export CSV-TSV Anki | P2 | ChatGPT | terminé | Tests |
| T-083 | 4 | FICHE | Génération de fiches sourcées, éditeur Markdown + LaTeX, carte mentale v1 | P1 | ChatGPT | terminé | Tests ; captures |
| T-084 | 4 | FICHE | Export PDF (QtWebEngine), Word, Markdown | P1 | ChatGPT | terminé | Fiche de 10 formules exportée, pages vérifiées à l'œil |
| T-085 | 4 | EXO | Modèles d'exercices paramétrés avec corrigés calculés par les moteurs, barème, erreurs classiques | P1 | ChatGPT | terminé | Le corrigé repasse le correcteur ; réponses fausses refusées |
| T-086 | 4 | EXO | Correcteur : tolérance, unités, équivalence SymPy ; QCM et questions de cours générés et étiquetés | P1 | ChatGPT | terminé | Tests |
| T-087 | 4 | EXAM | Analyse assistée des annales (« sur N annales »), examen blanc, chronomètre, reprise après plantage | P1 | ChatGPT | terminé | Tests de reprise |
| T-088 | 4 | EXAM | Correction finale, note sur 20, révisions ciblées ; khôlle texte | P2 | ChatGPT | terminé | Tests |
| T-089 | 4 | PROFIL | Maîtrise par chapitre avec oubli progressif, étiquettes d'erreurs, explication affichée | P1 | ChatGPT | terminé | Tests · maîtrise, erreurs, ciblage et affichage |

## Phase 5 — Organisation

| ID | Phase | Module | Tâche | Priorité | Assigné | État | Critère de fin |
|---|---|---|---|---|---|---|---|
| T-090 | 5 | NOTES | Fixtures JSON générées avec Node depuis `calculer` de `moyennes-auriga-ipsa` (lecture seule) | P1 | ChatGPT | terminé | 15 cas · tests/fixtures/auriga_s1.md |
| T-091 | 5 | NOTES | Portage Python des règles (préréglage IPSA Aéro 2 S1, indicatif, source citée), mêmes résultats que le JS | P1 | ChatGPT | terminé | Ma211 = 13,20 · 15 scénarios JS vérifiés |
| T-092 | 5 | NOTES | Saisie, import CSV / Excel / JSON, simulation, note nécessaire, absences, graphiques | P1 | ChatGPT | terminé | Tests ; captures |
| T-093 | 5 | NOTES | Proposer à Ketan (sans rien écrire dans son dépôt) le bouton « Exporter pour AeroStudy » du script Tampermonkey | P3 | ChatGPT | terminé | Proposition écrite dans `docs/integrations/` |
| T-094 | 5 | PLAN | Algorithme de planification déterministe et explicable, import ICS, replanification | P1 | ChatGPT | terminé | Tests de l'acceptation §8.15 |
| T-095 | 5 | PLAN | Calendrier hebdomadaire modifiable, Pomodoro, mode concentration, rappels Windows | P1 | ChatGPT | terminée | Calendrier, Pomodoro et rappels locaux. Maquette 6 comparée. Bannière Windows à confirmer manuellement. |
| T-096 | 5 | DASH | Tableau de bord complet, chaque recommandation avec son « pourquoi » | P1 | ChatGPT | terminé | §8.2, comparaison maquette 1, données synthétiques, parcours Windows et suite complète |
| T-097 | 5 | PROFIL | Profil complet : temps par matière, préférences, résumé local ajouté au prompt | P2 | ChatGPT | terminé | §8.16 · Profil, temps, préférences et résumé réservé à Ollama local. ADR-056, 116 tests ciblés. |

## Phase 6 — Extensions

| ID | Phase | Module | Tâche | Priorité | Assigné | État | Critère de fin |
|---|---|---|---|---|---|---|---|
| T-098 | 6 | PROV | `OpenAIProvider`, `AnthropicProvider`, clés dans le Gestionnaire d'identifiants (repris de Noor) | P1 | ChatGPT | terminé | ADR-057, 159 tests ciblés. Appels en ligne non activés. |
| T-099 | 6 | PROV | Budgets quotidien et mensuel bloquants, table de prix datée, modèle inconnu au tarif le plus cher | P1 | ChatGPT | terminé | ADR-058, 88 tests ciblés, dépenses et diagnostic, fournisseurs simulés. |
| T-100 | 6 | SECU | Fenêtre de consentement montrant exactement ce qui part ; routage explicite | P1 | ChatGPT | terminé | ADR-059, 132 tests ciblés, refus et envoi ponctuel sur HTTPS simulé |
| T-101 | 6 | VOIX | Reconnaissance faster-whisper (taille choisie après mesure), voix Windows, interruption (bargein) | P2 | ChatGPT | en revue | ADR-060, dictée, lecture et interruption vocale, mesures tiny/base. Reste essai micro et sortie sonore avec Ketan |
| T-102 | 6 | VOIX | Khôlle orale | P3 | ChatGPT | en revue | Essai noté via lanceur sur entrée synthétique. Essai humain restant |
| T-103 | 6 | NOOR | API locale pour Noor (127.0.0.1, jeton aléatoire, désactivée par défaut) + `docs/integrations/noor.md` | P2 | ChatGPT | terminé | 84 tests ciblés, six fonctions testées en HTTP local. Noor non modifié |

## Phase 7 — Publication

| ID | Phase | Module | Tâche | Priorité | Assigné | État | Critère de fin |
|---|---|---|---|---|---|---|---|
| T-119 | 7 | Audit de vérité | Contrôler les parcours et les libellés selon le lot A | P1 | ChatGPT | en revue | 14 écrans à 1 024 × 640, fiches, examens, cartes, notes et planning après relance. B-005, B-006, B-011, B-012 et B-015 à B-017 corrigés dans les sources. Recette matérielle et paquet actualisé restants. |
| T-104 | 7 | PERF | Détecteur de blocage du thread UI > 100 ms, tableau de diagnostic complet | P1 | ChatGPT | terminé | 55 tests ciblés, diagnostic contrôlé en clair et sombre |
| T-105 | 7 | PERF | `docs/PERFORMANCE.md` : mesures datées (configuration, Noor lancé ou non) | P1 | ChatGPT | terminé | docs/PERFORMANCE.md, quatre essais bureau et trois questions locales |
| T-106 | 7 | INST | Paquet PyInstaller (mode dossier) et installateur Windows si stable | P2 | ChatGPT | en revue | review6 installé sur review5, anciennes versions et données fictives conservées. 54 tests réussis et contrôle du binaire validé. Essai sur compte Windows vierge restant. |
| T-107 | 7 | — | README anglais et français, captures réelles, démonstration, guide utilisateur, ROADMAP, CHANGELOG, CONTRIBUTING, SECURITY | P1 | ChatGPT | en revue | 66 liens locaux vérifiés dans 13 documents. Démonstration GIF décodée et captures des deux README examinées. Relecture de Ketan restante. |
| T-108 | 7 | — | Audit final : licences, secrets, données personnelles, fichiers protégés | P1 | ChatGPT | en revue | 173 commits à 1db438f et métadonnées de dix images examinés. Deux anciennes pièces à arbitrer. Attributions Chromium et droits de diffusion à confirmer. review5 précède B-015 à B-017. |
| T-109 | 7 | — | Publication du dépôt sur GitHub. 14/12/2026 : première version « en cours de développement » préparée sur `main` (README.md, README.fr.md, captures dans `docs/screenshots/`, contrôle de l'historique)  ; publiée le 14/12/2026 sur https://github.com/Ketan-070707/aerostudy-ai (push forcé décidé par Ketan pour remplacer un ancien prototype) ; CI verte sur 3.12 et 3.13. Brouillon local docs/RELEASE_DRAFT.md. Version publique finale à approuver | P1 | Ketan | en cours | Dépôt public, CI verte |
