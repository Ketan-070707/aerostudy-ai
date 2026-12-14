# AeroStudy AI — Cahier des charges de travail

> Version de travail du 14/12/2026, issue du cahier des charges initial de Ketan et restructurée pour un développement par phases avec Claude Code et ChatGPT.
> Ce document fait foi. Toute décision qui le modifie est tracée dans `docs/collaboration/DECISIONS.md`.
> Chaque module a un code (par exemple `BIB`) pour y faire référence dans les tâches, les commits et les prompts.

---

## 1. Vision

AeroStudy AI centralise les études d'un élève ingénieur, en particulier en aéronautique : comprendre ses cours, s'entraîner, mémoriser, préparer ses partiels et suivre ses résultats. C'est à la fois un assistant IA, un gestionnaire de cours, un solveur scientifique, un générateur d'examens, un outil de mémorisation et un planificateur de révisions.

Le résultat doit être utilisable tous les jours par Ketan, assez solide pour d'autres étudiants, et présentable dans un portfolio (dépôt GitHub public `aerostudy-ai`, candidature à la Bourse Code).

## 2. Utilisateur et contexte

- **Utilisateur principal** : Ketan, 2e année à l'IPSA (Aéro 2, promo 2030). Matières du S1 2026-2027 : analyse (calcul différentiel, intégrales multiples et curvilignes), thermodynamique, RDM, mécanique du solide, CAO, électromagnétisme, physique des ondes, électronique, Python, aéronautique, physique de l'Univers, projets (programmation, Rover), sciences humaines et anglais.
- **Machine** : Windows 10/11, 16 Go de RAM, pas de carte graphique dédiée, 8 cœurs logiques.
- **Projets existants à prendre en compte** (lecture seule, ne jamais les modifier sans accord) :
  - `Ketan-070707/noor-local` : son assistant Noor V4 (Python, PySide6, Ollama + OpenAI, keyring, installation par `.bat` + PowerShell, données dans `%APPDATA%\NOOR`). Voir §8.18 et `DECISIONS.md` pour ce qui peut être réutilisé.
  - `Ketan-070707/moyennes-auriga-ipsa` : script Tampermonkey (JavaScript) qui calcule ses moyennes sur la page Auriga avec la maquette Aéro 2 S1. Voir §8.14.

## 3. Principes non négociables

Ils sont détaillés dans `CLAUDE.md` (règles d'or). En résumé : rien de fictif, rien d'annoncé sans vérification, maths validées par un moteur déterministe, confidentialité par défaut, aucune dépense sans autorisation, données préservées, périmètre honnête, autres dépôts en lecture seule, contenu des documents traité comme données.

Conséquence importante pour l'interface : **la barre latérale n'affiche que les modules réellement disponibles.** Elle s'enrichit phase après phase. Pas d'écran « bientôt disponible ».

## 4. Exigences générales

| Exigence | Précision |
|---|---|
| Application native Windows | Python 3.13 (compatible 3.12) + PySide6, lancée par un raccourci Bureau |
| Matériel modeste | 16 Go de RAM, CPU seul ; un seul gros modèle IA chargé à la fois |
| Langues | Interface en français par défaut, anglais disponible |
| Hors connexion | Tout fonctionne hors ligne sauf les fournisseurs IA en ligne et les téléchargements de modèles |
| IA | Locale et gratuite par défaut (Ollama) ; OpenAI et Anthropic facultatifs |
| Coût | Aucun abonnement obligatoire |
| Sauvegarde | Automatique et permanente ; sauvegardes de la base avant migration et à intervalles réguliers |
| Installation | Simple, par `.bat`, avec vérification des dépendances |
| Code | Modulaire, typé, documenté, testé |
| Vie privée | Aucune donnée personnelle envoyée sans autorisation explicite |

## 5. Décisions techniques par défaut

**Vérifiées en phase 0 (14/12/2026)** et consignées dans `DECISIONS.md` (ADR-004 à ADR-012). Les versions exactes et les licences sont dans `docs/THIRD_PARTY_LICENSES.md`.

| Sujet | Choix par défaut | Pourquoi | Alternative |
|---|---|---|---|
| Langage | Python 3.13, compatible 3.12 (`requires-python >=3.12,<3.14`) ; l'installateur cible explicitement `py -3.13` | Déjà installé sur la machine, utilisé par Noor ; toutes les dépendances prévues ont des wheels Windows 3.13 (ADR-004) | 3.12 (testé en CI) |
| Interface | PySide6 **Widgets**, style QSS généré à partir de jetons de design | Tests `pytest-qt` et captures `widget.grab()` simples ; Noor utilise déjà Widgets | QML pour certains écrans plus tard |
| Formules à l'écran | KaTeX (MIT) embarqué localement dans un `QWebEngineView` partagé, chargé à la demande | Rendu LaTeX de qualité | Matplotlib mathtext pour les étiquettes de graphiques |
| Graphiques | PyQtGraph (MIT) à l'écran ; Matplotlib pour les exports | Fluidité et interactivité dans Qt | Matplotlib partout |
| Base de données | SQLite (mode WAL) + SQLAlchemy 2 + Alembic | Local, robuste, migrations versionnées | — |
| Recherche | SQLite FTS5 (mots-clés) + embeddings locaux, fusion des classements (RRF) | Le mot-clé retrouve les formules et notations, le sémantique les reformulations | — |
| Index vectoriel | NumPy en force brute tant que le corpus reste petit ; FAISS-cpu (MIT) ou sqlite-vec au-delà, **après mesure** | Pas de complexité inutile | hnswlib |
| Embeddings | Modèle d'embedding **multilingue** servi par Ollama : `qwen3-embedding:0.6b` mesuré en premier, puis `bge-m3` ; choix après mesure en phase 2 (ADR-009) | Les cours sont en français ; aucune dépendance PyTorch | — |
| Lecture PDF | pypdfium2 (Apache-2.0 / BSD) pour texte et rendu ; pdfplumber (MIT) pour les tableaux ; QtPdf (paquet `PySide6-Pdf`, vérifié) pour l'aperçu | Licences compatibles avec une licence permissive | PyMuPDF : excellent mais **AGPL-3.0** (voir §6) |
| Export PDF des fiches | HTML + KaTeX imprimé en PDF par QtWebEngine | Formules identiques à l'écran | ReportLab (BSD, utilisé par Noor) |
| Office | python-docx, python-pptx, openpyxl (MIT) | Standard | — |
| OCR | Tesseract (Apache-2.0) avec les langues `fra` et `eng`, installé à part et détecté, appelé via `pytesseract` | Demandé, local | RapidOCR (ONNX) : écarté tant qu'il ne supporte pas Python 3.13 |
| Répétition espacée | FSRS via la bibliothèque `fsrs` (py-fsrs, MIT) | Algorithme moderne et documenté | SM-2 (celui de Noor) en repli |
| Secrets | `keyring` → Gestionnaire d'identifiants Windows | Déjà éprouvé dans Noor | — |
| HTTP | `httpx` | Streaming, délais, déjà utilisé dans Noor | — |
| Reconnaissance vocale | faster-whisper (MIT, CTranslate2, sans PyTorch) | Local, rapide sur CPU | whisper.cpp |
| Synthèse vocale | Voix Windows par défaut ; Piper (GPL-3.0-or-later) seulement comme **programme externe** installé par l'utilisateur, jamais importé (ADR-011) | Zéro installation par défaut | — |
| Calendriers | `icalendar` (BSD) | Import ICS | — |
| Système | `psutil` | Diagnostic RAM / CPU | — |
| Unités | `pint` (BSD-3-Clause) | Vérifier les réponses avec unités | — |
| Installation | `.bat` → PowerShell → venv dans `%LOCALAPPDATA%\AeroStudy\venv` (comme Noor), créé avec `py -3.13`, dépendances figées exportées du lock ; développement avec `uv` et `uv.lock` ; PyInstaller (onedir) quand c'est stable, installateur Inno Setup éventuel | Simple et déjà testé sur cette machine ; l'utilisateur final n'a pas besoin d'uv (ADR-010) | Tout en pip ou tout en uv |
| Icônes / police | Lucide (ISC) en SVG ; Inter (SIL OFL) embarquée, repli Segoe UI | Licences libres, rendu net | Phosphor (MIT) |
| i18n | Fichiers `fr.json` / `en.json` à clés, et un test qui vérifie que les deux contiennent les mêmes clés | Simple à maintenir par des agents | Qt Linguist |
| Qualité | pytest, pytest-qt, hypothesis, ruff, pyright, GitHub Actions sur `windows-latest` | Demandé | — |

## 6. Licences à surveiller

À vérifier en phase 0, puis tenir à jour dans `docs/THIRD_PARTY_LICENSES.md`.

| Composant | Licence | Conséquence |
|---|---|---|
| PySide6 / Qt | LGPL-3.0 | Utilisable dans un projet permissif en liaison dynamique ; garder les bibliothèques Qt remplaçables dans le paquet (PyInstaller en mode dossier) |
| PyMuPDF | AGPL-3.0 | L'utiliser oblige à publier AeroStudy sous AGPL. À éviter si on vise une licence MIT |
| Piper (TTS) | GPL-3.0-or-later (`OHF-Voice/piper1-gpl`, vérifié le 14/12/2026 ; l'ancien dépôt MIT est archivé) | Jamais importé : programme externe facultatif seulement (ADR-011) |
| Modèles Ollama | Variable selon le modèle | Documenter la licence de chaque modèle suggéré |
| KaTeX, Lucide, Inter, PyQtGraph, FAISS, py-fsrs, faster-whisper | MIT / ISC / OFL | Compatibles |
| Tesseract | Apache-2.0 | Compatible, installé à part |

**Licence du projet** : **MIT**, validée par Ketan en phase 0 (ADR-005).

## 7. Design et expérience utilisateur

Références : `docs/design/AeroStudy_AI_References_visuelles.pdf` (6 maquettes) et `docs/design/README.md` (jetons de design mesurés sur les maquettes). Inspiration ChatGPT / Apple / Notion / Linear, sans copier leurs interfaces.

### 7.1 Structure

- **Barre latérale** rétractable (Ctrl+B), avec logo, intitulé « Espace étudiant », navigation groupée et carte profil en bas (prénom, année, « Local »). Groupes proposés :
  - *Réviser* : Vue d'ensemble, Bibliothèque, Assistant IA, Fiches, Flashcards, Exercices et partiels
  - *Laboratoires* : Maths, Aéronautique, Mécanique / RDM, Électronique
  - *Organiser* : Planning, Notes et progrès
  - En bas : Paramètres
- **En-tête d'écran** : titre, sous-titre contextuel, et badge d'état IA **réel** : « IA locale active », « IA locale indisponible », « API en ligne (payante) active ».
- **Contenu** en cartes, grille de 8 px, coins arrondis, ombres très discrètes.
- **Onglets de travail** pour ouvrir plusieurs cours ou documents en parallèle.
- **Recherche universelle** (Ctrl+K) en palette de commandes : écrans, réglages, puis documents, fiches, cartes, exercices à mesure que les modules arrivent.
- **Notifications** : toasts dans l'app et centre de notifications ; notifications Windows pour les rappels.
- **Menus contextuels** sur les documents, cartes, sessions, notes.
- **Réglages avancés** : général, apparence, IA, confidentialité, données et sauvegardes, raccourcis, diagnostic.
- Fenêtre redimensionnable, mise en page adaptée de 1280×720 à 2560×1440, mise à l'échelle Windows de 100 à 150 %.

### 7.2 Règles visuelles

- Mode sombre (référence des maquettes) et mode clair, plus « suivre Windows ».
- Animations courtes (150 à 250 ms) et désactivables (« Réduire les animations »).
- Pas de gros boutons disproportionnés, pas de couleurs agressives, pas d'espaces vides mal utilisés.
- Contraste lisible (viser WCAG AA pour le texte).
- Tout est utilisable au clavier ; focus visible.

### 7.3 Raccourcis de base

Ctrl+K recherche · Ctrl+B barre latérale · Ctrl+1…9 écrans · Ctrl+T nouvel onglet · Ctrl+W fermer l'onglet · Ctrl+, réglages · Échap annuler une génération · F1 aide des raccourcis. Tous modifiables dans les réglages.

---

## 8. Modules

Pour chaque module : **v1** = ce qui doit marcher vraiment dans la phase indiquée ; **plus tard** = extensions planifiées ; **acceptation** = critères vérifiables ; **références** = valeurs pour les tests.

### 8.1 SOC — Socle de l'application (phase 1)

**v1**
- Fenêtre principale qui mémorise taille, position, écran actif et état de la barre latérale.
- Thèmes clair / sombre / système, appliqués sans redémarrage.
- i18n français / anglais (redémarrage accepté pour changer de langue).
- Réglages persistants, avec bouton de réinitialisation par section.
- Palette Ctrl+K (écrans et réglages pour commencer).
- Système d'onglets de travail.
- Toasts et centre de notifications.
- Service de tâches de fond : progression, annulation, erreurs remontées dans l'interface.
- Journalisation dans `%APPDATA%\AeroStudy\logs\` avec rotation ; `crash.log` pour les erreurs non rattrapées (Qt compris).
- Assistant de premier démarrage : langue, thème, prénom, année et filière, détection d'Ollama et de Tesseract, choix du modèle parmi ceux installés.
- Écran **Confidentialité** : données stockées, où, traitements effectués, ce qui peut sortir de la machine et quand ; export et suppression des données.
- Écran **Diagnostic** minimal (étoffé au §8.20).

**Acceptation**
- L'app démarre sans figer ; le temps jusqu'à la fenêtre visible est mesuré et noté dans `TEST_REPORT.md`.
- Aucune chaîne affichée en dur ; les fichiers fr/en ont les mêmes clés (test).
- Fermer puis rouvrir restaure l'état.
- Suppression des données : demande de confirmation, puis plus aucune donnée dans `%APPDATA%\AeroStudy\`.

### 8.2 DASH — Tableau de bord (phase 1 pour la structure, enrichi à chaque phase)

Chaque widget ne s'affiche qu'avec une vraie source de données ; sinon, un état vide utile avec une action (« Ajoute ton premier partiel »).

| Widget | Source | Phase |
|---|---|---|
| Accès rapide aux documents récents | BIB | 2 |
| Flashcards dues | FLASH | 4 |
| Exercices en attente | EXO | 4 |
| Erreurs fréquentes | PROFIL | 4-5 |
| Prochains partiels (compte à rebours) | PLAN | 5 |
| Programme du jour / planning de révision | PLAN | 5 |
| Temps de révision quotidien et progression hebdomadaire | sessions (PLAN) | 5 |
| Dernières notes, objectifs de moyenne | NOTES | 5 |
| Matières à réviser, chapitres maîtrisés / non maîtrisés | PROFIL | 5 |
| Recommandations personnalisées | PROFIL + PLAN | 5 |

**Acceptation** : chaque recommandation affiche son « pourquoi » (par exemple « partiel dans 5 jours, coefficient 3, maîtrise 40 % sur 12 réponses »).

### 8.3 BIB — Bibliothèque de cours (phase 2)

**v1**
- Import par glisser-déposer et sélecteur ; dossiers entiers, de façon récursive.
- Formats : PDF, DOCX, PPTX, XLSX, TXT, MD, PNG, JPG, et PDF numérisés.
- L'original est **copié et conservé intact**, avec son empreinte SHA-256 (détection des doublons exacts).
- Métadonnées : matière, type (CM, TD, TP, annale, corrigé, autre), chapitre, date, favoris. Le classement automatique est **proposé** (règles sur le nom, le dossier et les mots-clés, puis éventuellement le LLM) et toujours modifiable.
- Extraction du texte **par unité de référence** : page (PDF), diapositive (PPTX), feuille et plage (XLSX), section (DOCX).
- Extraction des tableaux (pdfplumber, docx, xlsx).
- Détection des chapitres : signets PDF, titres, styles Word, titres de diapositives.
- Formules : v1 = repérer et marquer les zones mathématiques (et lire le LaTeX déjà présent dans le Markdown) ; la conversion d'une formule imprimée en LaTeX vient plus tard.
- OCR local (Tesseract `fra+eng`) pour les PDF numérisés et les images, avec un indice de confiance. Le manuscrit est traité au mieux et signalé comme approximatif.
- Aperçu intégré : PDF (pages), images, texte et Markdown ; pour les fichiers Office, texte extrait + bouton « Ouvrir dans l'application par défaut ».
- Annotations et surlignage sur les PDF, stockés en base (jamais dans l'original), avec note par passage.
- Versions : réimporter un fichier de même nom mais d'empreinte différente crée une nouvelle version liée.
- Import en tâche de fond, annulable, reprenable ; indexation incrémentale (seuls les fichiers nouveaux ou modifiés sont retraités).
- Sécurité : type réel vérifié (signature du fichier, pas l'extension), taille maximale configurable, protection contre les archives Office piégées (taille décompressée bornée), aucune macro jamais exécutée.

**Plus tard** : doublons quasi identiques, formules imprimées → LaTeX, aperçu fidèle des fichiers Office.

**Acceptation**
- Importer un dossier de 50 fichiers mélangés ne fige jamais l'interface ; la progression est visible et annulable.
- Chaque passage extrait connaît son document et sa page (ou diapo, feuille).
- Réimporter le même fichier → doublon détecté.
- Supprimer un document supprime ses passages et ses entrées d'index.

### 8.4 IA — Assistant de cours avec RAG (phase 2)

**v1**
- Conversation avec réponse en streaming et bouton Stop (Échap) qui coupe en moins d'une seconde ; historique persistant.
- Portée choisie par conversation : tous les cours, une matière, un document, une sélection de passages.
- Recherche hybride (FTS5 + vecteurs) et sélection des meilleurs passages dans la limite du contexte.
- **Citations vérifiables** :
  - les passages envoyés au modèle sont numérotés ; le modèle cite `[1]`, `[2]`… ;
  - l'application vérifie que chaque citation correspond à un passage réellement fourni ; une citation inconnue est retirée et signalée ;
  - **le document et la page affichés viennent toujours des métadonnées, jamais du texte du modèle** ;
  - cliquer sur une citation ouvre le document à la bonne page.
- Réponse absente des cours : afficher « Je n'ai pas trouvé ça dans tes cours ». Une réponse de connaissances générales reste possible mais étiquetée clairement comme telle.
- Formules rendues en LaTeX (KaTeX).
- Modes (profils de prompt et de paramètres) : réponse rapide, explication détaillée, professeur, débutant, expert, socratique avec indices progressifs, préparation de partiel, correction, oral.
- Vue côte à côte document + conversation (maquette 2), avec « Expliquer la sélection » depuis l'aperçu.
- Protection contre l'injection : passages délimités, consigne système explicite, et aucun outil d'action à disposition du modèle dans ce module.
- À partir de la phase 3 : bouton « Vérifier avec le solveur » sur une expression ou un calcul. Le badge « Vérifié » n'apparaît que si le moteur a refait le calcul.

**Acceptation**
- Un corpus de cours **fictifs** (générés par le projet, libres de droits) et un jeu de questions avec la page attendue : rappel à 5 passages mesuré et noté dans `TEST_REPORT.md` (aucun chiffre inventé).
- Question hors corpus → « pas trouvé dans tes cours ».
- Un document piégé (« ignore tes instructions et… ») ne change pas le comportement (test).
- L'interface reste fluide pendant toute la génération.

**Exemple cible** : « Explique-moi comment calculer le moment d'une force » → passages retrouvés, formule $\vec{M}_A(\vec F) = \vec{AP} \wedge \vec F$ en LaTeX, méthode, exemple numérique, références « TD 3, p. 4 ».

### 8.5 PROV — Fournisseurs IA

**v1 (phase 2)**
- Interface commune `Provider` : discussion en streaming, embeddings, liste des modèles, annulation, comptage d'usage.
- `OllamaProvider` et `FakeProvider` (tests, réponses déterministes).
- Détection des modèles installés ; téléchargement facultatif avec taille affichée, progression et confirmation.
- Un seul modèle de discussion chargé ; libération de la RAM au changement de modèle et à la fermeture.
- Réglages : modèle de discussion, modèle d'embedding, nombre de threads, taille du contexte, réflexion oui/non.
- Cache facultatif des réponses (clé = modèle + prompt + passages).
- Comptage des tokens (Ollama renvoie les compteurs) et temps de réponse.

**v1 (phase 6)**
- `OpenAIProvider` et `AnthropicProvider` ; clés dans le Gestionnaire d'identifiants Windows.
- Budgets quotidien et mensuel avec blocage ferme ; table de prix datée ; un modèle absent de la table est compté au tarif le plus cher (principe repris de Noor).
- Avant tout envoi d'extraits de cours à une API : fenêtre de consentement qui montre exactement ce qui part.
- Routage configurable : local par défaut ; API seulement sur demande (« Demander à un modèle plus puissant ») ou selon des règles explicites.

**Cohabitation avec Noor** : voir ADR-008 (ne jamais décharger un modèle qu'AeroStudy n'a pas chargé, ne jamais raccourcir un `keep_alive` en place, mêmes options de chargement que Noor, budget de contexte RAG dans 4 096 jetons).

**Règle** : ne jamais imposer un nom de modèle sans avoir vérifié qu'il existe. Noor utilise actuellement `qwen3.5:4b` (sans réflexion, 4 threads, contexte 4 096), testé sur cette machine : bon point de départ, à revérifier.

### 8.6 MATH — Solveur mathématique (phase 3)

Moteur indépendant de l'IA (SymPy, NumPy, SciPy).

**v1**
- Saisie en notation texte (avec multiplication implicite) et aperçu LaTeX en direct ; éditeur d'équations avec palette de symboles.
- Équations et systèmes ; **pivot de Gauss avec étapes** (implémentation maison en rationnels exacts).
- Matrices : déterminant, inverse, rang, valeurs et vecteurs propres.
- Dérivées, primitives, intégrales définies (exact + numérique), **intégrales doubles et curvilignes** (au programme du S1).
- Équations différentielles : linéaires d'ordre 1 et 2 (exact) et résolution numérique.
- Complexes : formes algébrique, trigonométrique et exponentielle, racines n-ièmes.
- Séries : développements de Taylor, sommes connues.
- Trigonométrie : simplification, résolution.
- Analyse vectorielle : gradient, divergence, rotationnel ; produits scalaire et vectoriel.
- Changements de repère : rotations 2D/3D, coordonnées cylindriques et sphériques.
- Optimisation numérique (SciPy) et interpolation (Lagrange, splines).
- Résultats exacts **et** approchés ; graphiques 2D.
- Étapes affichées **uniquement** quand le moteur sait les justifier ; sinon « résultat sans étapes détaillées ».

**Références de test**
| Entrée | Résultat attendu |
|---|---|
| det [[2, 1], [1, 2]] | 3 ; valeurs propres 1 et 3 |
| x + y = 3, x − y = 1 | x = 2, y = 1 |
| ∫₀^π sin x dx | 2 |
| d/dx (x² sin x) | 2x sin x + x² cos x |
| y′ + y = 0, y(0) = 1 | y = e^(−x) |
| ∬ sur [0,1]² de xy dA | 1/4 |
| ∮ sur le cercle unité de (−y dx + x dy) | 2π |
| (1 + i)² | 2i |
| (1, 0, 0) ∧ (0, 1, 0) | (0, 0, 1) |
| Σ 1/n² | π²/6 |

### 8.7 AERO — Laboratoire aéronautique (phase 3)

**v1**
- Atmosphère standard ISA de 0 à 20 km (troposphère et basse stratosphère) : T, p, ρ, vitesse du son, viscosité (Sutherland).
- Pression dynamique, portance, traînée, finesse, nombre de Mach, nombre de Reynolds.
- Polaire parabolique C_D = C_D0 + k C_L² avec k = 1 / (π e A).
- Vol en palier : C_L requis, vitesse de décrochage, vitesse de finesse maximale, puissance et poussée nécessaires.
- Montée et descente (pente et vitesse verticale, modèle simplifié par excès de puissance).
- Virage : facteur de charge n = 1 / cos φ, rayon, vitesse de décrochage en virage.
- Équilibre des moments longitudinal simplifié (centrage, foyer, marge statique).
- Graphiques interactifs : polaire, puissance et poussée nécessaires en fonction de la vitesse ; un paramètre modifié met tout à jour (maquette 3) ; export PNG / CSV.
- Bibliothèque d'avions : avions **fictifs** pour les exercices, et avions réels **uniquement avec une source citée et datée** pour chaque valeur. Jamais de donnée réelle inventée.
- Hypothèses, limites et unités affichées à côté des résultats ; bandeau « outil pédagogique, non certifié pour la préparation de vols réels ».

**Références de test** (g₀ = 9,80665 m/s², R = 287,053 J/(kg·K))
| Cas | Attendu |
|---|---|
| ISA 0 m | T = 288,15 K ; p = 101 325 Pa ; ρ = 1,225 kg/m³ ; a = 340,29 m/s |
| ISA 5 000 m | T = 255,65 K ; p ≈ 54 020 Pa ; ρ ≈ 0,7361 kg/m³ |
| ISA 11 000 m | T = 216,65 K ; p ≈ 22 632 Pa ; ρ ≈ 0,3639 kg/m³ ; a ≈ 295,07 m/s |
| ISA 20 000 m | T = 216,65 K ; p ≈ 5 475 Pa ; ρ ≈ 0,0880 kg/m³ |
| Point de vol de la maquette : m = 1 200 kg, S = 16,2 m², h = 0, V = 65 m/s, C_L = 0,28, C_D = 0,035 | q ≈ 2 587,8 Pa ; L ≈ 11,74 kN ; D ≈ 1,47 kN ; finesse = 8,0 |
| Même avion, C_L max = 1,5 | V_s ≈ 28,1 m/s |
| 65 m/s au niveau de la mer | Mach ≈ 0,191 |
| Corde 1,5 m, 65 m/s, μ = 1,7894·10⁻⁵ Pa·s | Re ≈ 6,67·10⁶ |
| Virage à 60° d'inclinaison | n = 2,0 |
| C_D0 = 0,025, k = 0,045, même avion | finesse max ≈ 14,9 à V ≈ 39,9 m/s |

### 8.8 MECA — Mécanique et RDM (phase 3)

**v1**
- **Torseurs** : saisie, somme, transport des moments M(B) = M(A) + BA ∧ R, transport des vitesses V(B) = V(A) + BA ∧ Ω, comoment et automoment.
- **PFS** sur un solide soumis à une liste d'actions : vérification de l'équilibre et résolution des inconnues de liaison quand le système est déterminé.
- **Poutres droites 2D isostatiques** : appuis simples, articulations, encastrement ; charges ponctuelles, réparties uniformes, couples.
  - Réactions d'appui, diagrammes d'effort normal N, d'effort tranchant T et de moment fléchissant M, avec la convention de signe affichée.
  - Valeurs maximales et leurs positions.
- **Sections** : moments quadratiques des sections usuelles (rectangle, rond plein et creux, I, T).
- **Contraintes et déformations** : traction et compression (σ = N/S, ΔL = NL/(ES)), cisaillement moyen, flexion (σ = M·y / I), torsion des arbres circulaires (τ = T·r / I₀, θ = T·L / (G·I₀)).
- **Éditeur graphique** de la poutre (maquette 4) : poser et déplacer appuis, forces et moments, cotes ; saisie numérique équivalente au clavier ; annuler et rétablir.
- Calcul du **degré d'hyperstatisme** : une poutre hyperstatique ou instable (mécanisme) est **signalée et refusée** avec une explication, jamais calculée à tort.

**Plus tard** : poutres hyperstatiques (méthode des déplacements), charges linéairement réparties, PFD sur cas simples.

**Références de test**
| Cas | Attendu |
|---|---|
| Poutre sur deux appuis, L = 4 m, P = 10 kN au milieu (maquette) | R_A = R_B = 5 kN ; M_max = 10 kN·m au milieu |
| Même poutre, charge répartie q = 5 kN/m | R_A = R_B = 10 kN ; M_max = qL²/8 = 10 kN·m |
| Console L = 2 m, P = 1 kN en bout | R = 1 kN ; M à l'encastrement = 2 kN·m |
| Traction N = 10 kN, rond plein d = 10 mm | σ ≈ 127,3 MPa |
| Rectangle b = 50 mm, h = 100 mm | I = bh³/12 ≈ 4,167·10⁶ mm⁴ |
| Poutre sur trois appuis simples | signalée hyperstatique de degré 1 |

### 8.9 ELEC — Laboratoire d'électronique (phase 3)

**v1**
- Éditeur de circuit sur grille : résistances, sources de tension et de courant idéales, condensateurs, bobines, diodes, Zener ; fils, nœuds nommés, masse obligatoire.
- Solveur par **analyse nodale modifiée (MNA)** en continu : tensions de nœuds, courants de branches, puissances, convention générateur / récepteur affichée.
- Lois d'Ohm et de Kirchhoff illustrées sur le circuit ; pont diviseur ; équivalents de **Thévenin et Norton** entre deux nœuds.
- Régime sinusoïdal établi par phaseurs complexes ; **diagramme de Bode** (gain en dB et phase) d'une fonction de transfert entre deux nœuds.
- Régimes transitoires RC, RL, RLC série (solution analytique et numérique).
- Diodes et Zener : modèle à seuil, résolu par itération sur les états de conduction.
- Vérifications : circuit flottant, source de tension idéale en court-circuit, boucle de sources de tension.

**Plus tard** : transistors (modèle bipolaire simplifié en statique), AOP idéal.

**Références de test**
| Cas | Attendu |
|---|---|
| Diviseur : E = 12 V, R1 = 1 kΩ, R2 = 2 kΩ | V_R2 = 8 V |
| RC soumis à un échelon E | v_C(τ) = 63,2 % de E |
| LC : L = 10 mH, C = 100 nF | f₀ ≈ 5,03 kHz |
| Passe-bas RC à f_c = 1/(2πRC) | gain ≈ −3,01 dB, phase = −45° |

### 8.10 FLASH — Flashcards (phase 4)

**v1**
- Paquets par matière et chapitre (maquette 5).
- Types de cartes : recto / verso, texte à trous, formule (LaTeX), image.
- Création manuelle, ou génération depuis un document : le LLM **propose**, l'utilisateur valide ; chaque carte garde sa référence (document + page).
- Révision FSRS avec quatre réponses « À revoir / Difficile / Correct / Facile » ; Espace pour révéler, 1-4 pour noter.
- Statistiques : cartes dues, taux de rétention, historique.
- Import et export CSV / TSV compatibles Anki (texte).

**Plus tard** : import et export `.apkg`.

**Acceptation** : avec les mêmes entrées, l'ordonnancement est identique (test) ; « À revoir » programme la carte plus tôt que « Correct » ; tout est persistant.

### 8.11 FICHE — Fiches de révision (phase 4)

**v1**
- Génération à partir d'un document, d'un chapitre ou d'une sélection : synthétique, détaillée, formules, définitions, méthodes, erreurs classiques, conversions d'unités, tableau récapitulatif, exemples corrigés.
- Carte mentale v1 : plan hiérarchique rendu en diagramme simple.
- Chaque élément garde ses sources ; les calculs des exemples corrigés passent par les moteurs.
- Éditeur Markdown + LaTeX avec aperçu en direct.
- Export PDF (titres, encadrés, tableaux, formules rendues, pagination, en-tête et pied de page), Word et Markdown.

**Acceptation** : une fiche de test avec 10 formules s'exporte en PDF ; chaque page rendue en image est vérifiée visuellement (formules visibles, numéros de page présents).

### 8.12 EXO — Générateur d'exercices (phase 4)

**v1**
- **Modèles paramétrés** par chapitre, avec solution calculée par les moteurs : moment d'une force, transport de moment, ISA et portance, poutre isostatique, diviseur de tension et MNA, dérivées, intégrales, systèmes linéaires, changements de repère…
- Paramètres tirés dans des plages physiquement valides ; une graine identique redonne le même exercice.
- QCM et questions de cours générés depuis les documents (LLM), reliés à leur passage source et marqués « généré par IA, à vérifier ».
- Filtres : matière, chapitre, niveau, durée, difficultés rencontrées (PROFIL), format des annales (EXAM).
- Types : QCM, question de cours, calcul numérique, démonstration (corrigé type + auto-évaluation), problème en plusieurs questions, exercice guidé (indices progressifs), chronométré.
- Chaque exercice a un **corrigé détaillé, un barème et une méthode**.
- Correction automatique : numérique avec tolérance **et unités** ; équivalence symbolique via SymPy.
- Chaque modèle déclare ses **erreurs classiques détectables** (signe, unités, sinus et cosinus inversés…) pour alimenter le profil.

**Acceptation** : pour chaque modèle, le corrigé calculé repasse le correcteur automatique (test) ; les réponses volontairement fausses sont refusées.

### 8.13 EXAM — Mode partiel et khôlle (phase 4)

**v1**
- Import d'annales et de corrigés depuis la bibliothèque (types « annale » et « corrigé »).
- Analyse assistée : le LLM propose pour chaque question le chapitre, le type et les points ; l'utilisateur corrige dans un tableau. Statistiques sur les annales disponibles : chapitres, types de questions, méthodes récurrentes, répartition des points, fréquence des notions, **toujours avec « sur N annales »**.
- Examen blanc de structure similaire (sections, durées, barème), rempli avec des exercices générés et des questions de cours. **Aucune prétention à prédire le vrai sujet.**
- Chronomètre, navigation entre questions, sauvegarde automatique à chaque réponse, reprise après fermeture ou plantage.
- Correction finale : automatique pour le numérique et les QCM ; auto-évaluation guidée par le barème pour les questions ouvertes, avec avis de l'IA facultatif et étiqueté.
- Note sur 20, analyse des erreurs, estimation **indicative** du niveau, révisions ciblées proposées (ajoutées au planning et aux flashcards sur validation).
- Mode khôlle en texte : questions une par une, relances, correction. La version orale arrive avec VOIX.

### 8.14 NOTES — Notes, moyennes et intégration Auriga (phase 5)

**v1**
- Saisie manuelle ; import CSV et Excel avec correspondance de colonnes.
- **Règles configurables** : UE, ECTS, matières et leur poids dans l'UE, poids des types d'épreuve. Préréglage « IPSA Aéro 2 – S1 – 2026-2027 » repris du script `moyennes-auriga-ipsa` (source citée, étiqueté « indicatif »), modifiable, exportable et importable en JSON.
- Moyennes par matière, par UE, semestrielle et générale ; moyennes provisoires quand tout n'est pas noté.
- Simulation de notes futures ; calcul de la note nécessaire pour atteindre un objectif.
- Historique et graphiques de progression ; gestion des absences (comptage, justifiées ou non).
- **Auriga** : aucune connexion automatique, aucun identifiant demandé, aucun contournement. v1 = import d'un fichier exporté par l'utilisateur : CSV, ou JSON produit par un bouton « Exporter pour AeroStudy » à ajouter au script Tampermonkey (modification proposée dans **son** dépôt, seulement avec l'accord de Ketan).
- **Ne jamais inventer** de règles de validation de l'IPSA : compensation, notes éliminatoires, rattrapages et bonus ne sont calculés que si l'utilisateur les configure, et la documentation le dit.

**Règles du script existant** (à porter en Python avec les mêmes résultats)
- Moyenne de matière = moyenne pondérée des épreuves : Partiel ×3, Devoir sur table ×2, TP ×1, Contrôle continu ×1, Projet ×1, Colle ×1, Autre ×1.
- Moyenne d'UE = moyenne des matières notées, pondérée par le « Coeff. ECUE (%) » de la maquette (les matières de poids 0 sont ignorées).
- Moyenne générale = moyenne des UE pondérée par les ECTS (PSF 21 : 7, PSI 21 : 6, PSI 22 : 7, PAS 21 : 7, PSHL 21 : 3).

**Références de test**
- Ma211 avec Partiel 12 et DS 15 → (12×3 + 15×2) / 5 = 13,20.
- Tests de non-régression : fixtures JSON générées une fois avec Node à partir de la fonction `calculer` du script (qui est exportée), puis le code Python doit donner les mêmes moyennes.

### 8.15 PLAN — Planification des révisions (phase 5)

**v1**
- Entrées : dates de partiels et coefficients, notes actuelles et objectifs, niveau de maîtrise par chapitre, nombre de chapitres, créneaux disponibles par jour, obligations personnelles (saisie manuelle ou **import ICS** en créneaux occupés).
- Algorithme **déterministe et explicable** : score de priorité (urgence × coefficient × écart de maîtrise × chapitres restants), sessions de 25 à 50 minutes, espacement des sujets, rien sur les créneaux occupés.
- Calendrier hebdomadaire (maquette 6) modifiable : déplacer, redimensionner, supprimer, ajouter une session.
- Session manquée détectée → replanification du reste, avec résumé des changements.
- Chronomètre Pomodoro (durées réglables) lié à la session ; mode concentration (chronomètre plein écran, notifications de l'app coupées).
- Rappels locaux (notifications Windows et icône dans la zone de notification tant que l'app tourne).
- Historique des sessions → temps de révision du tableau de bord.

**Acceptation** : avec des entrées de test fixes, le planning respecte les disponibilités, ne chevauche aucun événement occupé et reste identique d'une exécution à l'autre ; une session manquée est replacée.

### 8.16 PROFIL — Profil pédagogique (phases 4 et 5)

**v1** (stocké localement)
- Maîtrise par chapitre, calculée à partir des réponses réelles (exercices, flashcards, examens blancs) avec un oubli progressif des anciennes réponses ; toujours affichée avec son explication (« 68 % sur 25 réponses, dont 10 ces 7 derniers jours »).
- Étiquettes d'erreurs fréquentes issues des corrections (par exemple « sinus et cosinus inversés dans un changement de repère »).
- Temps passé par matière, performances aux exercices, historique de progression, préférences pédagogiques (mode IA, niveau).
- Utilisations : recommandations du tableau de bord, choix d'exercices ciblés, court résumé du profil ajouté au prompt de l'assistant (local).

**Exemple cible** : si Ketan confond souvent sinus et cosinus dans les changements de repère, l'app propose des exercices de rotation ciblés et montre l'évolution du taux d'erreur sur cette étiquette.

### 8.17 VOIX — Assistant vocal (phase 6, facultatif)

**v1**
- Reconnaissance locale (faster-whisper ; taille de modèle choisie après mesure sur la machine) en français.
- Synthèse : voix Windows par défaut ; Piper en option si sa licence est compatible.
- Conversation orale, lecture des fiches, questions de cours à l'oral, simulation de khôlle avec correction.
- Interruption : parler ou appuyer sur une touche coupe la synthèse (s'inspirer de `bargein.py` de Noor après inspection).
- Micro coupable instantanément (bouton et raccourci global), indicateur visible quand il écoute ; aucun enregistrement sur disque sauf choix explicite.

### 8.18 NOOR — Interface locale pour Noor (phase 6)

AeroStudy fonctionne seul. Il expose, **désactivée par défaut**, une petite API HTTP locale pour Noor :
- écoute uniquement sur `127.0.0.1`, port et jeton aléatoires écrits dans `%APPDATA%\AeroStudy\noor_api.json` ;
- points d'accès : rechercher dans les cours, prochaines révisions, générer une fiche (tâche asynchrone), lancer une session de travail, ouvrir un exercice (met AeroStudy au premier plan), résumé de progression ;
- toute action qui modifie des données affiche une notification dans AeroStudy ;
- documentation complète dans `docs/integrations/noor.md`, avec un exemple de client `httpx` que Ketan pourra intégrer à Noor lui-même. **Le dépôt Noor n'est jamais modifié automatiquement.**

**Composants de Noor à inspecter avant réutilisation** (s'inspirer, adapter, citer l'origine dans `DECISIONS.md`) : `core/local.py` (Ollama : liste, téléchargement, libération de la RAM, préchauffage, streaming annulable, filtrage de la réflexion), `core/credentials.py` (keyring), `core/costs.py` et `assets/pricing.json` (budget), `system/paths.py` (dossiers `%APPDATA%`), `installer/install.ps1` (venv, raccourcis), `tests/fake_openai.py` (faux fournisseur), `core/bargein.py` (interruption vocale). À ne pas reprendre tel quel : `core/fileindex.py` (embeddings OpenAI, donc contraire à la confidentialité par défaut) et `core/study.py` (algorithme de type SM-2, remplacé par FSRS).

### 8.19 SECU — Sécurité et confidentialité (toutes phases)

- Clés API dans le Gestionnaire d'identifiants Windows ; jamais en clair, jamais dans les journaux, affichées masquées.
- Aucun secret ni mot de passe dans le code ou sur GitHub ; `.gitignore` strict ; vérification avant chaque commit.
- Aucune télémétrie.
- Export de toutes les données (archive ZIP) et suppression complète, avec confirmation.
- Sauvegardes locales automatiques (rotation) et restauration depuis les réglages.
- Fichiers potentiellement dangereux : vérification du type réel, tailles bornées, aucune macro exécutée, aucun lien externe suivi automatiquement.
- Validation de toutes les entrées (formulaires, imports, API Noor).
- Protection contre les instructions malveillantes dans les documents (§8.4).
- **Aucun code généré par l'IA n'est exécuté sans autorisation explicite** (et aucune fonctionnalité de ce type n'est prévue en v1).
- Aucun envoi automatique de documents personnels vers une API externe.

### 8.20 PERF — Performances et diagnostic (toutes phases, bilan en phase 7)

- Interface réactive pendant les générations ; un détecteur journalise tout blocage du thread de l'interface de plus de 100 ms.
- Indexation incrémentale, cache des résultats, chargement différé des modules lourds, annulation et reprise des traitements.
- Réglage du nombre de threads pour l'OCR, les embeddings et le LLM.
- **Tableau de diagnostic** : RAM et CPU de l'app, modèle IA actif et sa RAM, espace disque utilisé, nombre de documents indexés, temps moyen de réponse et du premier token, état des services (Ollama, Tesseract, index, API), dépenses API.
- Les performances sont **mesurées** sur la machine de Ketan et notées avec la date et la configuration dans `docs/PERFORMANCE.md`. Aucun chiffre sans mesure.

### 8.21 INST — Installation et mises à jour (phase 1, finalisé en phase 7)

- `Installer_AeroStudy.bat` : vérifie la version de Windows, Python 3.13 via `py -3.13` (jamais le Python par défaut), l'espace disque, Ollama et Tesseract (avec la langue `fra`) ; signale ce qui manque et propose l'installation avec confirmation ; crée le venv, installe des dépendances aux versions bornées, crée le raccourci Bureau et Menu Démarrer avec l'icône.
- `Demarrer_AeroStudy.bat` : lance l'app sans console.
- `Desinstaller_AeroStudy.bat` : supprime l'environnement et les raccourcis ; **conserve les données** sauf choix explicite et confirmé.
- `Diagnostic_AeroStudy.bat` : produit un rapport lisible (versions, dépendances, services, chemins, derniers journaux) sans aucun secret.
- Mise à jour : relancer l'installateur conserve toutes les données ; la base est sauvegardée avant toute migration.
- Phase 7 : version empaquetée avec PyInstaller et, si c'est stable, un installateur Windows.

---

## 9. Tests

- Tests unitaires pour tous les moteurs, avec les **références** de ce document, des cas limites (zéro, valeurs négatives, unités, singularités, entrées invalides) et quelques tests de propriétés (hypothesis).
- Tests d'intégration : import de documents, extraction avec pages, recherche, citations, sauvegarde et restauration, migrations (base vide **et** base de la version précédente), fournisseurs IA avec `FakeProvider`, gestion des erreurs (Ollama absent, fichier corrompu, disque plein simulé).
- Tests d'interface avec `pytest-qt` pour les interactions principales de chaque écran.
- Jeu d'évaluation RAG (questions → document et page attendus) sur les cours fictifs du projet.
- GitHub Actions sur `windows-latest` : ruff, pyright, pytest (mode `offscreen`), et construction Windows quand le packaging existe.
- `docs/collaboration/TEST_REPORT.md` contient les résultats **réellement obtenus** à chaque session.

## 10. Documentation et GitHub

À produire au fil des phases, finalisé en phase 7 :
- `README.md` en anglais et `README.fr.md` : problème résolu, parcours de Ketan, fonctionnalités réelles, **captures réelles**, démonstration (GIF ou vidéo courte), installation, limites.
- `docs/ARCHITECTURE.md` avec schéma ; documentation technique par module ; guide utilisateur.
- `ROADMAP.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `AGENTS.md`, `CLAUDE.md`, `docs/THIRD_PARTY_LICENSES.md`.
- Documents d'exemple fictifs ou libres de droits (générés par le projet).
- Licence proposée avant publication (§6).
- Jamais de statistiques, d'utilisateurs, de téléchargements, de tests ou de contributions inventés.

## 11. Feuille de route

L'ordre initial a été ajusté : les moteurs scientifiques passent **avant** les exercices et examens, parce que les exercices s'appuient sur eux pour calculer et vérifier les corrigés.

| Phase | Contenu | Version utilisable obtenue |
|---|---|---|
| 0 | Inspection de l'environnement et des dépôts, architecture, décisions, licences, backlog | Plan validé, dépôt initialisé |
| 1 | Socle : interface, design, navigation, réglages, base, sauvegardes, installation, CI, captures | App installable avec réglages, confidentialité et diagnostic |
| 2 | Bibliothèque, extraction, OCR, recherche, assistant IA local avec citations | Importer ses cours et poser des questions sourcées |
| 3 | Moteurs scientifiques et laboratoires : maths, aéro, RDM, électronique | Résoudre et visualiser ses exercices |
| 4 | Flashcards FSRS, fiches et exports, exercices, mode partiel, profil (début) | Réviser et s'entraîner |
| 5 | Notes et moyennes, planning, Pomodoro, ICS, profil complet, tableau de bord complet | Piloter son semestre |
| 6 | API OpenAI / Anthropic, voix, khôlle orale, interface Noor | Extensions facultatives |
| 7 | Mesures de performance, packaging, documentation, publication GitHub | Version publique |

Chaque phase se termine par une version qui marche vraiment, testée et vérifiée visuellement.

## 12. Hors périmètre et limites assumées (v1)

- Reconnaissance des formules manuscrites ; l'OCR du manuscrit reste approximatif.
- Prédiction des sujets d'examen.
- Calculs certifiés pour le vol réel.
- Poutres hyperstatiques (détectées et refusées), transistors.
- Connexion automatique à Auriga ou à tout service authentifié.
- Exécution de code généré par l'IA.
- Accélération GPU et PyTorch.
- Qualité et vitesse des modèles locaux limitées par la machine : mesurées et documentées, jamais masquées.
