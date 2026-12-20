# Licences tierces

> Vérifiées le 14/12/2026 (PyPI, npm, GitHub, registre Ollama). « Prévue » = pas encore dans `pyproject.toml` ; elle y entre dans la phase indiquée, après revérification de la version.
> Licence du projet : **MIT** (ADR-005). Toute dépendance (A)GPL importée est refusée.

## Dossier Windows de validation du 19 décembre 2026

Le [script de collecte](../installer/package_notices.py) lit les tables PYZ et COLLECT de PyInstaller et les fichiers RECORD des distributions installées. Il ajoute les notices des ressources AeroStudy, de Python et du chargeur PyInstaller. Les chemins de l’inventaire sont relatifs. Les sous-dossiers de licences sont conservés, dont les 37 fichiers de PDFium. Les fichiers sont copiés à l’identique, puis comparés avec les sources à la vérification. La colonne de version du registre ci-dessous reste celle de la vérification initiale. Consulter NOTICES/inventory.json dans le paquet concerné pour les versions embarquées.

Le dossier local **review6** recense 47 distributions Python, 146 fichiers de notices et 243 fichiers natifs par chemin relatif. Les notices incluent le texte CC0 des palettes PyQtGraph. La correspondance avec les fichiers installés et leurs empreintes est contrôlée par le script. Les composants intégrés à une DLL nécessitent une revue supplémentaire, détaillée dans [l’audit](RELEASE_AUDIT.md).

### Qt dans le dossier Windows

Les métadonnées des roues PySide6 et Shiboken déclarent une option LGPL-3.0-only mais leur répertoire de licences ne fournit que LicenseRef-Qt-Commercial.txt. Conformément à ADR-005, le dossier conserve les DLL remplaçables. Les fichiers de `installer/licenses/` ajoutent à `NOTICES/Qt` les textes intégraux [LGPL v3](https://www.gnu.org/licenses/lgpl-3.0.txt) et [GPL v3](https://www.gnu.org/licenses/gpl-3.0.txt) de la FSF, ainsi qu’une note de provenance. Les tests contrôlent les empreintes des deux originaux téléchargés le 19 décembre 2026.

- Les conditions publiées par Qt pour [Virtual Keyboard](https://doc.qt.io/qt-6/qtvirtualkeyboard-index.html) et [Quick 3D](https://doc.qt.io/qt-6/qtquick3d-index.html) indiquent une licence commerciale ou GPLv3. Le paquet écarte le greffon de clavier virtuel et les outils de profilage QML qui entraînaient la collecte des deux DLL supplémentaires. La présence d’un fichier de support tel que Quick3DUtils ne suffit pas à établir son régime individuel.
- Pour [Qt Multimedia](https://doc.qt.io/qt-6/qtmultimedia-index.html), le paquet utilise le moteur Windows. Le contrôle refuse le greffon FFmpeg et les DLL autonomes recensées sur review4. Il ne couvre pas les codecs compilés dans d’autres bibliothèques.
- La roue PySide6-WebEngine 6.12.1.140 de cette construction déclare à l’exécution Qt WebEngine 6.140.0 et Chromium 140.0.7339.264. La [liste publiée par Qt pour WebEngine](https://doc.qt.io/qt-6/qtwebengine-licensing.html) distingue les composants de Qt et les licences tierces de Chromium. La page interne `chrome://credits/` n’a pas chargé lors de l’essai local. Le contrôle du 20 décembre 2026 a identifié le même numéro de version 6.140.0 sur la page Qt. Le tableau comporte 126 entrées tierces, dont FFmpeg, WebKit et trois entrées à licence spécifique. Ce nombre inclut des composants de sources et de plateformes différentes. Il ne détermine pas quels composants sont compilés dans le binaire Windows.

#### Vérification de la redistribution de review6

Le fichier `_internal/PySide6/Qt6WebEngineCore.dll` porte l’empreinte SHA-256 `c85ad4183f1bbca3bd8da16e89a156c4e47e1ed1485b4a4ef755dde0917a61c9`. L’inventaire contient les trois fichiers ajoutés sous `Qt/` et les quatre références commerciales des roues. Aucune entrée dédiée à Chromium ou FFmpeg n’y a été trouvée par nom. Le retrait des DLL multimédias autonomes ne suffit donc pas à clôturer la revue de WebEngine.

Avant de distribuer le dossier Windows, obtenir les paramètres de compilation et les sources correspondant à la roue 6.12.1.140, rapprocher les composants effectivement intégrés du [registre de Qt WebEngine](https://doc.qt.io/qt-6/qtwebengine-licensing.html), puis joindre les attributions applicables et contrôler les conditions d’accès aux sources. La simple concordance du numéro de version ne garantit pas une correspondance exacte des correctifs Chromium.

## Dépendances Python

| Paquet | Version vérifiée | Licence | Phase | Usage | Statut |
|---|---|---|---|---|---|
| PySide6-Essentials + shiboken6 | 6.12.1 | LGPL-3.0-only (ou GPL-2.0 / GPL-3.0) | 1 | Interface | **Utilisée** (lot B1) ; liaison dynamique |
| PySide6-Pdf | 6.12.1.140 | LGPL-3.0-only | 2 | Aperçu PDF | Prévue |
| PySide6-WebEngine (+ PySide6-Addons 6.12.1, même licence) | 6.12.1.140 | LGPL-3.0-only (ou GPL-2.0 / GPL-3.0) | 2 | Rendu KaTeX | **Utilisée** (T-061, 15/12/2026, téléchargement accepté par Ketan : 126 + 39 Mo) ; liaison dynamique ; importée seulement à la première formule |
| SQLAlchemy | 2.1.10 | MIT | 1 | ORM | **Utilisée** (lot A2) |
| alembic | 1.20.1 | MIT | 1 | Migrations | **Utilisée** (lot A2) |
| Mako | 1.4.3 | MIT | 1 | (dépendance d'Alembic : modèles de migration) | **Utilisée** (lot A2) |
| MarkupSafe | 3.0.4 | BSD-3-Clause | 1 | (dépendance de Mako) | **Utilisée** (lot A2) |
| typing-extensions | 4.16.0 | PSF-2.0 | 1 | (dépendance de SQLAlchemy) | **Utilisée** (lot A2) |
| httpx | 0.29.0 | BSD-3-Clause | 1-2 | HTTP (Ollama) | Prévue |
| psutil | 7.2.2 | BSD-3-Clause | 1 | Diagnostic | Prévue |
| keyring | 25.7.0 | MIT | 6 | Gestionnaire d’identifiants Windows | Utilisée (T-098, Windows uniquement) |
| jaraco.classes, jaraco.context, jaraco.functools | 3.4.0, 6.1.2, 4.6.0 | MIT | 6 | Dépendances de keyring | Utilisées |
| more-itertools | 11.2.1 | MIT | 6 | Dépendance indirecte de keyring | Utilisée |
| pywin32-ctypes | 0.2.3 | BSD-3-Clause | 6 | Accès au coffre Windows via keyring | Utilisée |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 (métadonnées du paquet) | 2 | Vecteurs de la recherche par le sens, calcul (phase 3) | Installée (lot 2-D, accord de Ketan pour le téléchargement) |
| scipy | 1.18.1 | BSD-3-Clause | 3 | Optimisation et interpolation | Installée, T-067. Roue Windows avec OpenBLAS (BSD-3-Clause), LAPACK (BSD-3-Clause-Open-MPI), runtime GCC (GPL-3.0-or-later WITH GCC-exception-3.1). Notices dans scipy-1.18.1.dist-info/LICENSE.txt. |
| sympy | 1.14.0 | BSD-3-Clause | 3 | Calcul rationnel exact | Installée, T-064 |
| mpmath | 1.3.0 | BSD-3-Clause | 3 | Dépendance de SymPy | Installée, T-064 |
| flexcache / flexparser | 0.3 / 0.4 | BSD-3-Clause | 3 | Dépendances Pint | Installées |
| platformdirs | 4.15.1 | MIT | 3 | Dépendance Pint | Installée |
| colorama | 0.4.6 | BSD-3-Clause | 3 | Dépendance PyQtGraph sous Windows | Installée |
| pint | 0.26.2 | BSD-3-Clause | 3 | Unités | Installée, lot 0 |
| pyqtgraph | 0.14.0 | MIT | 3 | Graphiques à l'écran | Installée, testée avec Qt 6.12 |
| matplotlib | 3.11.2 | PSF-based (Matplotlib License) | 3 | Exports de graphiques | Prévue |
| pypdfium2 | 5.15.2 | BSD-3-Clause / Apache-2.0 (+ licences de PDFium) | 2 | Texte et rendu PDF | Installée (lot 2-B1) |
| pdfplumber | 0.11.11 | MIT | 2 | Tableaux PDF | Installée (lot 2-B2) |
| pdfminer.six | 20260107 | MIT | 2 | (dépendance de pdfplumber) | Installée (lot 2-B2) |
| cryptography | 51.0.1 | Apache-2.0 ou BSD-3-Clause | 2 | (dépendance de pdfminer.six : PDF chiffrés) | Installée (lot 2-B2) |
| charset-normalizer | 3.5.3 | MIT | 2 | (dépendance de pdfminer.six) | Installée (lot 2-B2) |
| cffi | 2.1.1 | MIT-0 | 2 | (dépendance de cryptography) | Installée (lot 2-B2) |
| pycparser | 3.12 | BSD-3-Clause | 2 | (dépendance de cffi) | Installée (lot 2-B2) |
| python-docx | 1.2.0 | MIT | 2 | Word | Installée (exécution depuis le lot 2-B1 ; corpus d'exemple au lot 2-A) |
| python-pptx | 1.0.2 | MIT | 2 | PowerPoint | Installée (exécution depuis le lot 2-B1 ; corpus d'exemple au lot 2-A) |
| openpyxl | 3.1.5 | MIT | 2 | Excel | Installée (exécution depuis le lot 2-B1 ; corpus d'exemple au lot 2-A) |
| lxml | 6.2.1 | BSD-3-Clause | 2 | (dépendance de python-docx et python-pptx) | Installée |
| Pillow | 13.0.0 | MIT-CMU | 2 | (dépendance de python-pptx ; vérifie aussi les images importées) | Installée |
| XlsxWriter | 3.3.6 | BSD-2-Clause | 2 | (dépendance de python-pptx) | Installée |
| et-xmlfile | 2.0.0 | MIT | 2 | (dépendance d'openpyxl) | Installée |
| pytesseract | 0.3.13 | Apache-2.0 | 2 | Appel de Tesseract | Non retenue (lot 2-B2) : Tesseract est appelé directement (ADR-021) |
| fsrs | 6.3.4 | MIT | 4 | Répétition espacée | Installée, T-081 |
| icalendar | 7.3.3 | BSD-2-Clause | 5 | Import ICS | Prévue |
| faster-whisper | 1.2.1 | MIT | 6 | Reconnaissance vocale locale avec Silero VAD | Option voice |
| ctranslate2 | 4.9.3 | MIT | 6 | (dépendance de faster-whisper) | Option voice |
| av | 19.1.0 | BSD-3-Clause | 6 | Décodage, dépendance de faster-whisper | Option voice |
| huggingface-hub | 0.36.2 | Apache-2.0 | 6 | Dépendance de faster-whisper | Option voice |
| onnxruntime | 1.32.0 | MIT | 6 | Détection vocale CPU | Option voice |
| tokenizers | 0.23.3 | Apache | 6 | Segmentation | Option voice |
| faiss-cpu / sqlite-vec | 1.16.1 / 0.1.9 | MIT / MIT ou Apache-2.0 | 2+ | Index vectoriel | Seulement après mesure |

## Outils de développement (non distribués)

| Paquet | Version vérifiée | Licence | Statut |
|---|---|---|---|
| pytest | 9.2.0 | MIT | Utilisé (phase 0) |
| pytest-qt | 4.5.0 | MIT | **Utilisé** (lot B1) |
| sortedcontainers | 2.4.0 | Apache-2.0 | Tests de propriétés, dépendance Hypothesis |
| hypothesis | 6.173.3 | MPL-2.0 | Installé (phase 3), outil de test, non distribué |
| ruff | 0.17.7 | MIT | Utilisé (phase 0) |
| pyright | 1.1.414 | MIT | Utilisé (phase 0) |
| pyinstaller | 6.22.3 | GPL-2.0-or-later avec exception pour le bootloader | Outil de construction Windows (phase 7), l'exception permet de distribuer l'application sous MIT |

## Ressources embarquées

| Ressource | Version vérifiée | Licence | Phase | État |
|---|---|---|---|---|
| KaTeX | 0.19.1 | MIT | 2 | **Embarqué** (T-061) : `katex.min.js`, `katex.min.css`, `contrib/auto-render.min.js` et 20 polices woff2 dans `src/aerostudy/assets/katex/` (612 Ko), avec `LICENSE-KaTeX-MIT.txt` ; archive npm vérifiée par son empreinte SHA-512 |
| Lucide (icônes SVG, `lucide-static`) | 1.91.0 | ISC | 1 | **Embarquées** : 12 icônes (layout-dashboard, panel-left-close/open, settings, bell, x, search, keyboard, inbox, sun, moon, monitor) + `src/aerostudy/assets/icons/LICENSE-Lucide-ISC.txt`. Les 12 icônes ajoutées au lot 2-C et l'icône highlighter du lot 2-C2 (library, file-text, file-image, upload, folder, star, grid, list, trash, external-link, chevron-left/right) sont dessinées pour le projet (licence du projet) |
| Inter (police) | v4.1 | SIL OFL 1.1 | 1 | **Embarquée** : `InterVariable.ttf` + `src/aerostudy/assets/fonts/LICENSE-Inter-OFL.txt` |

## Logiciels externes (installés à part par l'utilisateur, jamais distribués)

| Logiciel | Version | Licence | Remarque |
|---|---|---|---|
| Ollama | 0.40.22 (installé) | MIT | Serveur IA local |
| Tesseract OCR | 5.4.0 via winget (UB Mannheim) ; 5.5.5 publiée en amont | Apache-2.0 | Non installé ; phase 2 |
| Piper (TTS) | `piper-tts` 1.9.1 | **GPL-3.0-or-later** | Jamais importé ; éventuel programme externe en phase 6 (ADR-011) |

## Modèles IA (téléchargés par l'utilisateur via Ollama)

| Modèle | Taille | Licence | Statut |
|---|---|---|---|
| `qwen3.5:4b` | 3,3 Go | Apache-2.0 (manifeste Ollama) | Installé ; modèle de discussion suggéré |
| `qwen3-embedding:0.6b` | 0,64 Go | Aucune licence dans le manifeste Ollama ; Apache-2.0 selon la fiche d'origine, à confirmer | À mesurer en premier (phase 2) |
| `bge-m3` | 1,16 Go | MIT (manifeste Ollama) | À mesurer en second (phase 2) |

## Écartés

| Composant | Licence | Raison |
|---|---|---|
| PyMuPDF 2.2 | AGPL-3.0 ou commerciale | Imposerait l'AGPL au projet (ADR-007) |
| rapidocr-onnxruntime 1.4.4 | Apache-2.0 | Exige Python < 3.13 |
| embeddinggemma | Conditions d'utilisation Gemma | Plus restrictive que MIT / Apache |
