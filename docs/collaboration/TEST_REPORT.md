# Rapport de tests

**20/12/2026 — T-106 et T-108** · review7 validé localement, quatre contrôles GitHub réussis.

Actions Windows 3.12 et 3.13. PR #1 à 67df9f0, 491 réussis et 2 ignorés par version. PR #2 à 4113a2b, 1 243 réussis, 1 échec test_previews et 2 ignorés par version. Après correction des libellés à 52451a6, 1 244 réussis et 2 ignorés par version. Tests ignorés faute de Tesseract, vérifiés en local sur les deux versions de Python et les deux copies initiales.

`installer/build_windows.ps1 -BuildId review7` puis `installer/check_windows.ps1 -BuildId review7` réussis. 146 notices et 1 139 fichiers vérifiés. Empreinte SHA-256 de AeroStudy.exe 1a0f43bb146bad831c57bd59c11b471abb4b7ddd0ed73b50c5c07fbc4389c170. `dist/review7/Install-AeroStudy.ps1 -LocalOnly` sur profil fictif. Ancienne version conservée, cible du raccourci identique au binaire attendu et base inchangée. Pas de vérification visuelle supplémentaire du binaire.

**20/12/2026 — T-119 et T-108** · B-018 reproduit et corrigé. Correctifs de confidentialité envoyés en PR #1 et #2.

Reproduction du test_previews en échec sur 4113a2b en simulant Tesseract absent, puis réussite après correction. Le premier test ajouté simulait trop tard la détection. Simulation du moteur à la source dans la bibliothèque, test sans Tesseract réussi. Avec QT_QPA_PLATFORM=offscreen, .venv/Scripts/python -m pytest -q --tb=short tests/ui/test_library_screen.py tests/core/test_i18n.py tests/documents/test_ocr.py tests/documents/test_enrichment.py donne 71 réussis, 0 échec et 0 ignoré. Ruff et Pyright sans erreur. Vérification visuelle du texte sur deux lignes en français sombre et anglais clair à 1 024 × 640. Les deux correctifs Git ont chacun passé 45 tests du corpus. Les deux tests OCR ignorés sur les machines Windows Actions ont réussi localement sur chacune des deux branches pour Python 3.12 et 3.13.

**20/12/2026 — T-108** · Deux correctifs de confidentialité validés localement pour les révisions distantes.

`git ls-remote --heads origin main preview/aerostudy-revision` et `git ls-tree` ont confirmé les anciennes versions sur les deux branches. GitHub Actions signale un succès sur le push de main à 7c3d1b1. Deux archives ZIP locales avec manifeste contrôlé et lecture intégrale. Essais sur deux copies créées depuis les archives Git de 7c3d1b1 et 68cfd9b, avec les quatre remplacements et la capture omise. Vérification des images référencées, des six diapositives et du champ last_modified_by sur un PowerPoint régénéré par chaque script.

`.venv/Scripts/python -m pytest -q --tb=short tests/rag/test_corpus.py` depuis la branche locale et via le même interpréteur avec PYTHONPATH dirigé vers le src de chaque copie. 45 réussis, 0 échec et 0 ignoré pour chacun des trois passages. Ruff check, format --check (409 fichiers) et Pyright réussis sur la branche locale. Aucun changement de programme, aucune vérification visuelle supplémentaire, aucune écriture distante.

**20/12/2026 — T-108** · Les 1 430 mêmes tests passent sur deux copies Git isolées sous Python 3.12 et 3.13.

Deux extractions sous build/rc-c4f2827 de `git archive --format=zip HEAD` à c4f2827, 527 chemins comparés à `git ls-files -z`. Python 3.12.15 installé dans ce dossier avec uv, sans inscription au registre ni ajout au PATH. Python 3.13.17 déjà disponible. Environnements indépendants avec `uv sync --locked --no-python-downloads --python 3.12` et équivalent 3.13. Les imports pointent vers les sources extraites. Dans chaque environnement, `ruff check .`, `ruff format --check .` (409 fichiers) et `pyright --pythonpath` avec le chemin de son interpréteur ont réussi. Pyright a signalé le répertoire .venv absent pour 3.13, dont l’environnement est dans v313 avec interpréteur explicite.

Avec QT_QPA_PLATFORM=offscreen et PYTHONUTF8=1, `python -m pytest -q --tb=short --junitxml=../rc312.xml` sous Python 3.12.15 donne 1 430 réussites en 887,42 s. Même commande avec rc313.xml sous Python 3.13.17, 1 430 réussites en 948,55 s. Zéro échec, erreur ou test ignoré. Identifiants identiques dans les deux XML. Une ConnectionResetError dans le journal du serveur de test 3.13. Aucune nouvelle inspection visuelle. Les résultats décrivent ces environnements locaux, sans exécution de GitHub Actions.

Les 1 139 chemins et empreintes SHA-256 du paquet correspondent au manifeste. Recherche historique sans nouvelle alerte. Le registre officiel Qt WebEngine 6.140.0 liste 126 entrées tierces, dont FFmpeg. Les composants effectivement liés dans la roue restent à confirmer.

**20/12/2026 — T-106** · Mise à jour review5 vers review6 validée sur profil fictif.

`dist/review6/Install-AeroStudy.ps1 -LocalOnly` avec LOCALAPPDATA, APPDATA et AEROSTUDY_DATA_DIR de recette. Empreintes des cibles avant et après comparées à review5 et review6. Ancienne version conservée, empreinte de la base identique. Démarrage natif de la nouvelle cible puis fermeture WM_CLOSE et sortie 0. Profil, document, deux fiches, schéma 0013 et sauvegarde 0012 vérifiés. Aucun essai visuel supplémentaire ni compte Windows neuf.

`$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/installer tests/ui/test_study_resume.py` · 54 réussis, 0 échec, 0 ignoré. `installer/check_windows.ps1 -BuildId review6` réussi. 146 notices et 243 binaires contrôlés. Recherche du profil dans 14 entrées, 3 526 modules PYZ et 154 membres ZIP sans occurrence. SHA-256 du binaire `00c352782fb361d03c279171062f9989f38e40a34b8316c96796665b1d502322`.

**19/12/2026 — T-107** · Contrôle des 66 liens locaux et des médias de présentation des deux README.

Vérification locale en Python des cibles Markdown et HTML par rapport au disque et à `git ls-files -z`. 66 cibles sur 66 accessibles dans 13 documents (deux README, CHANGELOG, ROADMAP, CONTRIBUTING, SECURITY, GUIDE, ARCHITECTURE, PERFORMANCE, RELEASE_DRAFT, RELEASE_AUDIT, THIRD_PARTY_LICENSES et PACKAGE). Liens externes et ancres exclus. Décodage complet avec Pillow de revision.gif, six images de 1 280 × 800 sur 14,2 s. Les deux PNG de présentation se chargent et ont été examinés visuellement en réduction. La fiche claire mesure 2 560 × 1 600 pixels et la boîte de khôlle sombre 1 520 × 1 100. Aucun microphone ni service externe. Les deux tests de reprise supplémentaires de T-119 sont distincts des 1 428 tests du passage global.

**19/12/2026 — T-108** · Audit étendu aux 173 commits accessibles à 1db438f et aux métadonnées des captures.

`git rev-list --objects --all` et `git cat-file --batch` · 173 commits, 1 377 arbres, 1 690 blobs. Les alertes textuelles sont les exemples de tests ou les adresses de non-réponse déjà identifiées, y compris les chemins fictifs du contrôle du paquet. Aucune entrée suivie sous build ou dist. Sur les 72 objets supplémentaires depuis 71846a0, aucun nouveau blob binaire ou chemin du profil recherché. Lecture Pillow des métadonnées de sept PNG, deux GIF et une icône. Zéro alerte sur les champs examinés. Ce contrôle n’analyse pas les pixels ni les références distantes absentes. Aucune nouvelle inspection visuelle pour ce lot documentaire.

**19/12/2026 — T-106** · Refus d’une mise à jour invalide et réinstallation de review5 vérifiés sur le profil fictif.

PowerShell 7 sur ce PC, variables LOCALAPPDATA, APPDATA et AEROSTUDY_DATA_DIR de test. Copie du script et du manifeste dans build. Premier essai avec l’empreinte erronée dans la copie et `-LocalOnly -Package` vers le dossier review5 intact. Refus sur AeroStudy.exe, empreintes inchangées du raccourci et de la base. Deuxième essai avec `.\dist\review5\Install-AeroStudy.ps1 -LocalOnly`. Contrôle de démarrage réussi, même cible de raccourci et base inchangée. Troisième contrôle par démarrage de cette cible et fermeture WM_CLOSE, sortie 0. Réglages, document, deux fiches, schéma 0013 et sauvegarde 0012 vérifiés. Trois contrôles conformes. Pas de contrôle visuel, de compte Windows neuf ni de menu Démarrer réel. Le rejet peut laisser un répertoire temporaire, comme prévu dans installer/PACKAGE.md.

**19/12/2026 — T-119** · Reprise des révisions, notes et planning vérifiée. B-015 à B-017 corrigés dans les sources.

Trois parcours sur profils fictifs distincts avec LOCALAPPDATA, APPDATA et AEROSTUDY_DATA_DIR de test, IA simulée indisponible et adresse de boucle locale. Création et vérification via les widgets de l’application Python hors écran, séparées par un démarrage natif de `dist/review5/AeroStudy/AeroStudy.exe` sur chaque profil. Fermeture par WM_CLOSE ciblée sur son processus, trois sorties 0. Le binaire intermédiaire a rouvert le profil et conservé le dernier écran. Les interactions métier et les captures ont été réalisées dans les sources.

- Import du PDF de mécanique, synthèse sourcée, modification sans clic sur Enregistrer et fermeture. Récupération des 1 661 caractères à l’identique, carte mentale, export Markdown comparé intégralement, modification retrouvée dans les fichiers DOCX et PDF relus. Sur une base séparée, restauration d’une fiche puis annulation via la sauvegarde de sécurité, deux réouvertures contrôlées.
- En anglais, carte FSRS révélée au clavier et évaluée 3. Examen repris à la seconde question avec les deux réponses et l’échéance initiale. La note reste indéterminée avant autoévaluation puis vaut 15/20 pour 2/3 et 1/1. Première tentative de saisie clavier trop tôt, réussie après activation effective de la fenêtre.
- Notes et planning. Moyenne observée 12, projection 13,2 et simulation TP 18 après reprise. Fichier de planning identique, séance déplacée de 50 minutes et trois créneaux occupés importés d’un ICS synthétique.

Contrôle hors écran à 1 024 × 640 pour les 14 écrans en anglais clair et français sombre. Inspection visuelle de la planche anglaise et de vues françaises ciblées, contrôle des champs de note en clair et sombre. Profil entier aux six hauteurs mesurées entre 640 et 800 px. Le changement de disposition des fiches attend désormais le calcul effectif des largeurs dans le test. Aucun compte Windows créé, aucun service réel d’école, aucune saisie micro, aucun paquet reconstruit.

Tests ciblés. Premier groupe de 30 réussi. Passage élargi intermédiaire de 57 réussites et un échec lié à la mesure anticipée des boutons. Après correction, `$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/ui/test_sheets.py::test_actions_fit_short_window tests/ui/test_assistant_screen.py::test_toolbar_does_not_overlap_at_minimum_width tests/ui/test_main_window.py::test_short_window_preserves_navigation_and_profile tests/ui/test_score_input.py tests/ui/test_study_resume.py` donne 6 réussites, 0 échec, 0 ignoré. Les deux tests de test_study_resume.py ont été ajoutés après la collecte de la suite globale. `.venv/Scripts/ruff.exe check .`, `.venv/Scripts/ruff.exe format --check .` (409 fichiers), `.venv/Scripts/pyright.exe` et `git diff --check` réussis.

Suite globale `$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short --durations=12 --junitxml=build/validation11.xml` · 1 428 réussis en 479,95 s, 0 échec, 0 erreur, 0 ignoré (XML vérifié). Deux ConnectionResetError dans le journal du serveur de test local. Quatre des six tests ciblés sont aussi dans cette suite.

**19/12/2026 — T-119** · Persistance de la fenêtre vérifiée sur deux lancements du binaire review5.

Deux lancements de `dist/review5/AeroStudy/AeroStudy.exe` via `Start-Process -WindowStyle Hidden` avec LOCALAPPDATA, APPDATA et AEROSTUDY_DATA_DIR isolés sous build. Prénom fictif, assistant de première ouverture déjà passé par configuration, Ollama sur une adresse de boucle locale indisponible. Base et window.ini initialement absents. Premier lancement à 2 586 × 1 671 pixels, redimensionnement Win32 de la fenêtre du processus de test, mesure effective à 2 074 × 1 351. Fermeture WM_CLOSE, création de la base et de window.ini. Deuxième processus à 2 074 × 1 351 avant toute intervention, écran overview enregistré. Deux sorties 0, un scénario réussi, aucun échec. Contrôle automatisé sans inspection visuelle. Ni reconstruction, ni suite complète, ni micro.

**19/12/2026 — T-108** · Paquet Windows review5 contrôlé, 1 419 tests réussis et 52 tests d’installation vérifiés sur le code final.

Dans la session PowerShell avec `$env:QT_QPA_PLATFORM='offscreen'`, `.venv/Scripts/python -m pytest -q --tb=short --durations=12 --junitxml=build/validation10.xml` a donné 1 419 réussites, 0 échec, 0 erreur et 0 ignoré en 780,89 s, dont 47 tests d’installation. Deux réinitialisations de connexion 10054 consignées par le serveur de test local sur 127.0.0.1. Les cinq tests de chemins de profil ont été ajoutés après le début de ce passage. Dernier contrôle ciblé sur le code final avec `.venv/Scripts/python -m pytest -q --tb=short tests/installer` · 52 réussis, 0 échec, 0 ignoré. Une première exécution dans l’environnement restreint avait donné 45 réussites et deux erreurs d’accès pour uv et la copie SQLite. Les mêmes 47 cas ont ensuite réussi dans la session Windows autorisée.

`.venv/Scripts/ruff.exe check .`, `.venv/Scripts/ruff.exe format --check .` (406 fichiers), `.venv/Scripts/pyright.exe`, `.venv/Scripts/pyright.exe installer tests/installer` et `git diff --cached --check` réussis. Vérification des dix liens locaux dans l’audit, le registre, le guide du paquet et le brouillon de publication.

`.\installer\build_windows.ps1 -BuildId review5` puis `.\installer\check_windows.ps1 -BuildId review5` réussis sous Windows. Contrôle répété hors écran, y compris la recherche du profil dans les archives. Même liste d’avertissements sur les imports facultatifs que review4. Aucun fichier .pyc autonome, profil de compilation non retrouvé. 1 139 fichiers, 671 613 439 octets, 146 notices, 47 distributions et 243 binaires vérifiés. SHA-256 de l’exécutable local `a9ecd39b43beecd7acf8362a69b3329d50f86f6fcdfa38a26ea856a78f6c203e`. La page interne chrome://credits/ de WebEngine n’était pas disponible.

`.\dist\review5\Install-AeroStudy.ps1 -LocalOnly` exécuté avec LOCALAPPDATA, APPDATA et AEROSTUDY_DATA_DIR dédiés au profil fictif de review4. Version précédente conservée et nouvelle cible du raccourci contrôlée. Empreinte de la base inchangée par l’installation. Démarrage du binaire via la cible du raccourci, fermeture normale ciblée par WM_CLOSE et sortie 0. Deux fiches, fichier, profil et sauvegarde 0012 lisibles. Aucun contrôle visuel supplémentaire de l’interface, aucune ouverture du microphone. Le test utilise le compte courant isolé par variables de processus.

**19/12/2026 — T-106** · Installateur Windows et mise à jour réelle de review3 vers review4 dans un profil de test.

`$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/installer tests/database/test_service.py tests/database/test_migrate.py tests/ui/test_calendar_zone.py tests/ui/test_math_view.py tests/ui/test_sheets.py` · 75 réussis, 0 échec, 0 ignoré, dont 38 tests d’installation. `.venv/Scripts/pyright.exe` et `.venv/Scripts/pyright.exe installer tests/installer` sans erreur. Ruff et formatage du dépôt OK (402 fichiers). Tests négatifs sur fichier altéré, absent ou supplémentaire et DLL extérieure de contenu identique.

`installer/build_windows.ps1 -BuildId review4`, puis `installer/prepare_folder.py dist/review4/AeroStudy` appelé séparément pendant la mise au point, intégré aux prochaines constructions. `installer/check_windows.ps1 -BuildId review4` réussi, y compris avec PATH réduit à Windows. 1 159 fichiers pour 694 293 186 octets, 266 binaires attribués, 143 notices. Les modules QML additionnels ne sont plus copiés. Avertissements de construction sur les imports optionnels OpenGL, pycparser, tzdata, scipy.special._cdflib et deux pilotes SQL.

Dossier de test sous build avec LOCALAPPDATA, APPDATA et AEROSTUDY_DATA_DIR dédiés. `Install-AeroStudy.ps1 -LocalOnly` pour review3 puis review4. Profil synthétique initial en 0012. Lancement de l’exécutable ciblé par le raccourci, migration et sauvegarde 0012 vérifiées. La fenêtre Qt cachée n’était pas repérée par MainWindowHandle. Fermeture normale par WM_CLOSE ciblée sur la fenêtre du processus de test, sortie 0. Ajout d’une deuxième fiche par le service de stockage. Mise à jour vers review4, ancienne version conservée, empreinte de la base inchangée par l’installateur. Après redémarrage, deux fiches, fichier, profil et sauvegarde conservés. Réinstallation identique réussie sans changement de la base ni de la cible. Aucun raccourci utilisateur réel créé.

**19/12/2026 — T-108** · Paquet review3 contrôlé et 1 399 tests réussis.

`$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short --durations=12 --junitxml=build/validation9.xml` · 1 399 réussis, 0 échec, 0 erreur, 0 ignoré en 617,83 s. Traces HTTP locales de déconnexion pendant les tests. `tests/installer` · 27 réussis. Un premier passage du test de notices dans un chemin temporaire long a provoqué WinError 206. Après raccourcissement des noms de la fixture, les 10 tests de notices passent aussi dans ce contexte. Ruff et formatage du dépôt, Pyright du projet, de installer et des scripts modifiés OK.

`installer/build_windows.ps1 -BuildId review3` et `installer/check_windows.ps1 -BuildId review3` · démarrage réussi, 3 925 fichiers et 790 361 375 octets, 143 notices et 517 binaires comparés, dont 445 associés aux distributions et 72 hors roues. Les trois copies de VCRUNTIME140.dll sont distinctes. Aucun cache .pyc ni chemin de profil recherché. Historique jusqu’à d282ae5, 167 commits, 1 339 arbres et 1 620 blobs. Mêmes alertes de tests et de métadonnées.

**19/12/2026 — T-107** · Démonstration actualisée avec la synthèse filtrée.

`$env:QT_QPA_PLATFORM='offscreen:configfile=tests/ui/offscreen.json'; .venv/Scripts/python -X utf8 scripts/record_demo.py` · six pages citées, six captures contrôlées visuellement, GIF décodé en 1 280 × 800 et 14,2 secondes. Ruff et Pyright du script OK.

**19/12/2026 — T-119** · B-012 corrigé pour la synthèse et le tableau, y compris via Noor.

Avant correction, les deux tests d’interface renforcés échouent et le PDF de mécanique donne deux pieds de page en synthèse et deux en tableau. Après correction, zéro dans les deux modes et six en détail. `$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/revision/test_sheets.py tests/ui/test_sheets.py tests/ui/test_noor.py tests/ui/test_sheet_export.py tests/documents/test_extract.py tests/rag/test_corpus.py` · 122 réussis, 0 échec, 0 ignoré. Une assertion intermédiaire a été adaptée à la segmentation des phrases abrégées. Ruff et Pyright ciblés OK. `Demarrer_AeroStudy.bat` instrumenté avec profil temporaire hors ligne, import, six pages citées, sauvegarde et relecture vérifiées. Quatre captures contrôlées en clair et sombre, 1 280 × 800 et 1 920 × 1 080.

**19/12/2026 — T-108** · Paquet review2 vérifié et suite finale de 1 382 tests réussie.

`$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short --durations=12 --junitxml=build/validation8.xml` · 1 382 réussis, 0 échec, 0 ignoré en 730,74 s sous Python 3.13.17. Des traces de connexion interrompue apparaissent dans le journal des serveurs HTTP locaux. `.venv/Scripts/ruff.exe check .`, `.venv/Scripts/ruff.exe format --check .` (399 fichiers), `.venv/Scripts/pyright.exe` et types des scripts modifiés OK.

`installer/build_windows.ps1 -BuildId review2` puis `installer/check_windows.ps1 -BuildId review2` · contrôle natif OK, 142 notices, 3 924 fichiers, 790 252 591 octets. Vérification des deux catalogues contre les sources et de l’inventaire par comparaison avec review1, aucune différence. Aucun .pyc ni chemin de profil recherché. Historique local revu jusqu’à 3bbf6f9 inclus, 164 commits, 1 320 arbres et 1 595 blobs. Même ensemble d’alertes. Les limites sont détaillées dans docs/RELEASE_AUDIT.md.

**19/12/2026 — T-107** · Démonstration de la révision sur le PDF fictif, du premier import à la carte mentale.

`$env:QT_QPA_PLATFORM='offscreen:configfile=tests/ui/offscreen.json'; .venv/Scripts/python -X utf8 scripts/record_demo.py` · import du PDF, contrôle de la page 2 et de la sauvegarde, carte mentale. Six captures vérifiées visuellement puis décodage du GIF, 1 280 × 800, 14,2 secondes, 370 148 octets. Vérification des liens locaux de six documents, aucun lien manquant. Ruff du dépôt et Pyright de scripts/record_demo.py OK.

**19/12/2026 — T-119** · Bibliothèque au singulier et libellés de stockage local corrigés en français et anglais.

`$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/ui/test_library_screen.py tests/core/test_i18n.py tests/ui/test_sheets.py` · 37 réussis, 0 échec, 0 ignoré. Premier essai 36/37 car le changement de langue des réglages ne prend effet qu’au prochain lancement. Le test vérifie les deux catalogues sur son traducteur isolé. `scripts/screenshots.py --library-only --output screenshots/library-review` · huit vues contrôlées, clair et sombre, 1280×800 et 1920×1080, barre ouverte et repliée. Ruff, formatage et Pyright du projet et de scripts/screenshots.py OK.

**19/12/2026 — T-108** · Notices du paquet review1, réinstallation isolée et migration vérifiées.

`$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short --durations=12 --junitxml=build/validation7.xml` sur la collecte initiale · 1 373 réussis, 0 échec, 0 ignoré, 641,45 s. Traces HTTP locales de refus dans les serveurs de test. Après ajout des contrôles de paquet, `.venv/Scripts/python -m pytest -q --tb=short tests/installer tests/database/test_service.py tests/database/test_migrate.py tests/ui/test_calendar_zone.py` · 41 réussis, 0 échec, 0 ignoré après correction des fichiers manquants de la fixture RECORD (37/41 au premier essai). Ruff et formatage du dépôt OK. Pyright ciblé installer, tests/installer et scripts/make_corpus.py OK.

`installer/build_windows.ps1 -BuildId review1` a produit un dossier séparé. Collecte avec `.venv/Scripts/python installer/package_notices.py build/package/review1/AeroStudy dist/review1/AeroStudy`, puis `installer/check_windows.ps1 -BuildId review1` hors écran et en mode natif, deux OK. 142 notices, 47 distributions, 3 924 fichiers au total, 790 252 452 octets. Aucun .pyc ni chemin de profil recherché. Avertissements de modules optionnels comme au premier passage. Historique au commit 78b272c, 161 commits, 1 298 arbres, 1 564 blobs, mêmes alertes de tests et de métadonnées. Détails et restrictions dans docs/RELEASE_AUDIT.md.

Sous PowerShell 7, `installer/install.ps1 -NoLaunch -NoShortcuts` deux fois avec LOCALAPPDATA, APPDATA et AEROSTUDY_DATA_DIR de test. Empreinte de la base 0012 inchangée à la réinstallation. `Demarrer_AeroStudy.bat` instrumenté sur ce profil, IA simulée indisponible, fiche présente en 0013 et dans la sauvegarde 0012, 14 écrans ouverts. Aucun compte Windows créé. Le .bat d’installation avec raccourcis reste à essayer sur session vierge.

**19/12/2026 — T-106** · Contrôle Windows étendu et conservation des environnements incompatibles.

`$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/installer tests/database/test_service.py tests/database/test_migrate.py tests/ui/test_calendar_zone.py` · 36 réussis, 0 échec, 0 ignoré. Depuis un dossier vide, `.venv/Scripts/python installer/package_entry.py --self-check` avec chemins absolus, résultat OK sous Python. Ruff et Pyright ciblés OK. Analyse des 3 802 fichiers du premier paquet, 14 chemins de profil trouvés dans les caches des migrations. Windows PowerShell 5.1 refuse l’exécution directe du script avec la politique active. Installation isolée lancée dans PowerShell 7 sans changer les réglages.

**19/12/2026 — T-119** · Générateur de documents fictifs vérifié en mode strict.

`.venv/Scripts/pyright.exe scripts/make_corpus.py` passe de 15 à 0 erreur. Ruff ciblé OK. Appel de `build()` et `preview_sheet()` avec répertoires temporaires, 16 fichiers générés et planche de prévisualisation écrite. Comparaison exacte des questions, du texte, du Markdown, de l’image PNG et de chaque entrée du PPTX avec le corpus suivi. La suite du dépôt tourne séparément.

**19/12/2026 — T-108** · Audit de prépublication et brouillon de diffusion locaux.

`$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/documents/test_extract.py tests/rag/test_corpus.py` · 90 réussis, 0 échec, 0 ignoré. Inspection de 158 commits et 1 539 blobs au point 1e95356. Vérification du PPTX par comparaison des entrées ZIP, seul docProps/core.xml diffère. Dix documents sans lien local cassé. Ruff OK. Pyright du projet (src et tests) sans erreur. Vérification additionnelle hors périmètre sur scripts/make_corpus.py, 15 erreurs de typage sur la version antérieure et 15 après changement. À reprendre séparément.

**19/12/2026 — T-107** · Documentation de validation en français et anglais.

Contrôle local des liens dans huit documents et revue des deux images déjà produites sur les profils de test. Aucun lien local manquant. Aucune vérification HTTP des liens externes.

**19/12/2026 — T-106** · Paquet Windows de validation construit et démarré, installation indépendante à vérifier.

`$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/installer tests/database/test_service.py tests/database/test_migrate.py` · 30 réussis, 0 échec, 0 ignoré, migration 0012 → 0013 et fiche témoin présente dans la sauvegarde. Ruff et Pyright ciblé OK. `installer/build_windows.ps1` avec PyInstaller 6.22.3 · 3 802 fichiers, 790 185 268 octets. `installer/check_windows.ps1` · OK sur ce PC avec profil temporaire, accès Noor désactivé et 14 écrans. Avertissements sur pyqtgraph.opengl, pycparser, tzdata, plugin QML, scipy.special._cdflib et pilotes SQL facultatifs. Pas de test des fonctions de chaque écran dans le paquet.

**19/12/2026 — T-105** · Mesures de démarrage, indexation et assistant local.

`$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/ui/test_performance.py tests/ui/test_privacy_and_diagnostics.py` · 13 réussis, 0 échec, 0 ignoré. Ruff et Pyright ciblé OK. Quatre essais de scripts/measure_desktop.py et une série de scripts/measure_chat.py --model qwen3.5:4b. Détail et limites dans docs/PERFORMANCE.md.

**19/12/2026 — T-104** · Diagnostic et journal des pauses de la boucle Qt.

`$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/ui/test_performance.py tests/ui/test_privacy_and_diagnostics.py tests/ui/test_noor.py tests/core/test_i18n.py tests/test_architecture.py` · 55 tests réussis, 0 échec, 0 ignoré. Import qVersion corrigé puis correction B-007 après 54/55. Ruff et Pyright OK. `scripts/screenshots.py --native --keys-only` · diagnostic et confidentialité vérifiés en clair et sombre. Les pauses de la capture incluent les attentes du script.

**19/12/2026 — T-119** · Audit de vérité initial, B-005 et B-006 corrigés.

`$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests --ignore=tests/ui` · 1 111 réussis hors UI, aucune erreur finale malgré des traces de connexions interrompues dans des serveurs de test. `$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/ui/test_first_run.py tests/ui/test_privacy_and_diagnostics.py tests/ui/test_flashcards.py tests/core/test_i18n.py` · 34 réussis après reprise de la formulation Tesseract attendue par le premier démarrage (33/34 au premier passage). Ruff et Pyright ciblé OK. Demarrer_AeroStudy.bat, profil temporaire, 14 écrans ouverts, activation, recherche et désactivation Noor OK. Inspection des boutons visibles actifs sans signal clicked ou pressed, hors bascules, aucune alerte. Recherche AST des principaux textes statiques et revue des except/pass UI. Ce contrôle ne teste pas toutes les interactions.

**19/12/2026 — T-103** · Interface locale Noor désactivée par défaut.

`undefined` · 84 réussis, 0 échec, 0 ignoré. Ruff et Pyright OK. HTTP sur boucle locale avec profil éphémère, cours fictif, deux activations, port occupé, refus, export, six fonctions et fermeture. Aucun appel de Noor réel. scripts/screenshots.py --native --keys-only, Confidentialité contrôlée en clair et sombre. Texte obsolète sur le stockage relevé pour la phase 7.

## 19/12/2026 — T-102 · Khôlle orale

`$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/ui/test_exam_review.py tests/ui/test_mock_exam.py tests/exams/test_marking.py tests/exams/test_papers.py tests/ui/test_oral_exam.py tests/ui/test_dictation.py tests/core/test_i18n.py tests/test_architecture.py`

Huit tests de référence avant modification. Premier lancement interrompu par une annotation évaluée avant import, corrigée avec annotations différées. Puis 56 réussis et un échec sur Échap. La fenêtre intercepte désormais ce raccourci et le test active la fenêtre modale. Deux tests dédiés réussis, puis 57 tests réussis, 0 échec et 0 ignoré. Ruff check . et format --check . OK (378 fichiers), Pyright global et ciblé 0 erreur. Suite globale non relancée.

`.venv/Scripts/python scripts/screenshots.py --native --exam-only` a produit 20 captures. Faible contraste en clair corrigé via PreviewText. Contrôle du corrigé clair et du dialogue de khôlle en clair à 1280×800 et en sombre à 1920×1080.

Demarrer_AeroStudy.bat, profil temporaire, lecture Windows à volume nul pour cette instance, micro remplacé par un échantillon de voix SAPI, transcription locale tiny. Question ouverte, indice, correction et note lus, 4 points auto-attribués sur 5 donnent 16/20, copie vérifiée inchangée. ENTRY_OK READS=4 SCORE=True WRITTEN_UNCHANGED RECOGNITION_OK. Test humain avec micro et haut-parleurs non réalisé.

## 19/12/2026 — T-101 · Interruption de la lecture

`$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/ui/test_dictation.py tests/voice tests/ui/test_sheet_voice.py tests/core/test_i18n.py tests/test_architecture.py tests/installer/test_installer_files.py tests/ui/test_sheets.py tests/ui/test_sheet_export.py tests/ui/test_assistant_screen.py tests/ui/test_consent.py tests/ui/test_main_window.py`

102 tests réussis, 0 échec, 0 ignoré en 148,83 s. Ruff check . et format --check . réussis (376 fichiers) après tri des imports, Pyright 0 erreur et 0 avertissement. Pas de nouvelle suite globale.

Avec la phrase synthétique de scripts/benchmark_voice.py, Silero a détecté de la parole sur 26 des 31 fenêtres, dès la première fenêtre de 384 ms. Le tampon de silence n’a pas déclenché d’arrêt. Ce résultat ne mesure pas le délai de coupure du matériel. Test via Demarrer_AeroStudy.bat avec profil isolé, voix WinRT au volume nul pour cette instance seulement et première fenêtre synthétique injectée à la place du micro. Résultat ENTRY_OK [1] Speaking, released, Ready, stopped=True. Windows déclare le format mono 16 kHz 16 bits compatible sur le périphérique par défaut, sans ouvrir de capture physique.

`.venv/Scripts/python scripts/screenshots.py --native --sheets-only` a produit douze captures. Contrôle visuel de Fiches en clair à 1280×800 et de la confirmation micro à 1280×800 en clair et 1920×1080 en sombre. Vérifier encore avec Ketan le son audible, la coupure globale depuis une autre application et la détection avec sa voix au casque.

## 19/12/2026 — T-101 · Dictée locale

`$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/ui/test_dictation.py tests/voice tests/ui/test_sheet_voice.py tests/core/test_i18n.py tests/test_architecture.py tests/installer/test_installer_files.py`

65 réussis, aucun échec ou test ignoré. Ruff et Pyright OK après correction des annotations de tests. `.venv/Scripts/python scripts/screenshots.py --native --voice-only` donne huit captures. Contrôle du dialogue clair et sombre et de l’Assistant clair à 1280×800. Demarrer_AeroStudy.bat sur profil et environnement temporaires avec modèles de développement, voix SAPI synthétique et entrée simulée, ENTRY_OK WM_HOTKEY_OK DRAFT_OK RECOGNITION_OK. Enregistrement réel du raccourci, message WM_HOTKEY injecté dans la fenêtre du test. Aucun micro physique, son sur haut-parleurs non testé. Environnement standard du lanceur absent.

`.venv/Scripts/python scripts/benchmark_voice.py` · Windows, Python 3.13, CPU int8, quatre threads, une phrase SAPI française de 4,35 s en mémoire. Un processus par modèle, trois transcriptions. Tiny chargé en 1,264 s, traitements 1,066 / 0,591 / 0,574 s, pic du processus 249,9 Mio. Base chargé en 1,526 s, traitements 1,556 / 1,144 / 1,090 s, pic 317,2 Mio. Ces mesures n’évaluent pas la précision sur une voix humaine. Les deux jeux de fichiers passent la vérification de scripts/install_voice_model.py.

## 19/12/2026 — T-101 · Lecture de fiches

`$env:QT_QPA_PLATFORM='offscreen'; uv run --offline --frozen pytest -q --tb=short tests/ui/test_sheets.py tests/revision/test_sheets.py tests/test_architecture.py tests/core/test_i18n.py tests/ui/test_sheet_voice.py`

55 tests avant ajout, puis 56 réussis, 0 échec, 0 ignoré (18,72 s). Simulation du moteur, arrêts et moteur absent. Signature du double corrigée après Pyright. Ruff check et format --check sur 370 fichiers OK, Pyright 0 erreur. WinRT Ready fr_FR sur ce poste, sortie sonore non testée. `.venv/Scripts/python scripts/screenshots.py --native --sheets-only` a produit huit captures, aperçu clair 1280×800 et carte sombre 1920×1080 contrôlés. Pas de nouvelle suite globale.

## 19/12/2026 — T-100 · Consentement et routage

`$env:QT_QPA_PLATFORM='offscreen'; uv run --offline --frozen pytest -q --tb=short tests/ui/test_consent.py tests/ai/test_online.py tests/ai/test_budget.py tests/rag/test_assistant.py tests/ui/test_assistant_screen.py tests/ui/test_main_window.py tests/test_architecture.py tests/core/test_i18n.py tests/ui/test_privacy_and_diagnostics.py tests/ui/test_settings_screen.py tests/ui/test_learning_profile.py`

132 réussis, 0 échec, 0 ignoré (165,22 s). Premier passage avant correction sur un périmètre plus petit, 101 réussis et 4 délais dépassés (indexation des trois scénarios et test_solver_claims). Ajout du fournisseur d’embeddings fictif manquant dans le module de test, puis reprise réussie y compris test_solver_claims. Refus, fermeture, budget nul, garde du brouillon, absence du résumé pédagogique, correspondance octet par octet du JSON, badge et suivi des tokens sur les deux fournisseurs simulés. Aucune clé réelle, aucun appel payant. Suite globale non relancée.

`.venv/Scripts/ruff.exe check . --output-format concise`, `.venv/Scripts/ruff.exe format --check .` (369 fichiers) et `.venv/Scripts/pyright.exe` réussis. `.venv/Scripts/python scripts/screenshots.py --native --keys-only` a produit 16 captures. Vérification visuelle de route-light-1280x800 et consent-light-1280x800, consent-dark-1920x1080 avec budget nul. `Demarrer_AeroStudy.bat` sur profil et environnement temporaires avec statut IA simulé et clic Qt programmé, ENTRY_OK ROUTE_OK DRAFT_OK. Le parcours avec cours fictifs est couvert par pytest.

19/12/2026 — T-099 · $env:QT_QPA_PLATFORM='offscreen'; uv run --offline --frozen pytest -q --tb=short tests/ai/test_budget.py tests/ai/test_online.py tests/ui/test_expenses.py tests/ui/test_api_keys.py tests/ui/test_settings_screen.py tests/ui/test_privacy_and_diagnostics.py tests/core/test_i18n.py tests/test_architecture.py · 88 réussites, 0 échec, 0 ignoré en 53,19 s. Ruff check . et format --check . OK, 367 fichiers. Pyright sans erreur ni avertissement. Demarrer_AeroStudy.bat sur profil temporaire, ENTRY_OK EXPENSES_OK ZERO_DEFAULT_OK PERSIST_OK (résultat récupéré après expiration du délai du script de contrôle, dossier de test nettoyé). scripts/screenshots.py --native --keys-only · 1280×800 et 1920×1080, contrôle clair et sombre après correction du contraste. Aucun fournisseur payant réel. Suite complète non relancée.

19/12/2026 — T-098 · $env:QT_QPA_PLATFORM='offscreen'; uv run --offline --frozen pytest -q --tb=short tests/ai/test_online.py tests/security tests/ui/test_api_keys.py tests/ui/test_settings_screen.py tests/core/test_i18n.py tests/test_architecture.py tests/installer/test_installer_files.py tests/ui/test_privacy_and_diagnostics.py tests/ui/test_main_window.py tests/ai/test_ollama_provider.py · 159 réussites, 0 échec, 0 ignoré en 91,77 s. Traces de fermeture de connexions du faux Ollama (WinError 10053) sans échec. .venv/Scripts/ruff.exe check . et format --check . OK, 363 fichiers. .venv/Scripts/pyright.exe · 0 erreur, 0 avertissement. Demarrer_AeroStudy.bat sur profil temporaire avec vérification Ollama et coffre simulés, ENTRY_OK MASK_OK BOTH_PROVIDERS_OK FORGET_OK. .venv/Scripts/python scripts/screenshots.py --native --keys-only · captures aux deux tailles, clair et sombre vérifiés. Backend WinVaultKeyring initialisé et persistance locale vérifiée sans toucher aux identifiants réels. Aucun appel réel aux fournisseurs. Suite globale non relancée.

19/12/2026 — T-097 · $env:QT_QPA_PLATFORM='offscreen'; uv run --offline --frozen pytest -q --tb=short tests/ai/test_ollama_provider.py tests/rag/test_assistant.py tests/ui/test_assistant_screen.py tests/ui/test_learning_profile.py tests/revision/test_profile.py tests/test_architecture.py tests/core/test_i18n.py tests/rag/test_prompting.py · 116 réussites, 0 échec, 0 ignoré en 84,75 s. Les traces de fermeture du serveur de test Windows ne provoquent aucun échec. Contrôles sur fournisseurs simulés, refus de cible distante, changement de modèle, historique, citations et parcours Qt avec PDF fictifs. Ruff check . et format --check . OK (357 fichiers), Pyright sans erreur ni avertissement. .venv/Scripts/python scripts/screenshots.py --native --planning-only, profil clair 1280×800 et sombre 1920×1080 contrôlés. Aucun appel à un modèle réel. Suite complète non relancée.

19/12/2026 — T-097 · $env:QT_QPA_PLATFORM='offscreen'; uv run --offline --frozen pytest -q --tb=short tests/revision/test_profile.py tests/revision/test_history.py tests/revision/test_week.py tests/test_architecture.py tests/ui/test_learning_profile.py tests/ui/test_main_window.py tests/ui/test_assistant_screen.py tests/ui/test_dashboard.py tests/ui/test_planning.py tests/core/test_i18n.py · 76 réussites en 30,88 s, 0 échec, 0 ignoré. Premier essai en environnement restreint avec .venv/Scripts/python -m pytest -q --tb=short tests/revision/test_profile.py tests/revision/test_history.py tests/revision/test_week.py tests/test_architecture.py tests/ui/test_learning_profile.py tests/ui/test_main_window.py tests/ui/test_assistant_screen.py tests/ui/test_dashboard.py tests/ui/test_planning.py tests/core/test_i18n.py · 64 réussites, 11 échecs dans test_assistant_screen (délai de 60 s pendant l’indexation des PDF fictifs observé dans le premier échec). Reprise hors ligne via uv avec fournisseurs simulés, test isolé puis lot complet réussi avec test supplémentaire de conservation du mode. .venv/Scripts/ruff.exe check . et format --check . OK (357 fichiers), .venv/Scripts/pyright.exe · 0 erreur, 0 avertissement. Demarrer_AeroStudy.bat dans un profil temporaire avec checker simulé, ENTRY_OK FOCUS_OK DASH_OK PROFILE_OK. scripts/screenshots.py --native --planning-only en clair et sombre 1280×800 et 1920×1080, contraste du tableau corrigé et contrôlé. Pas de nouvelle suite globale après T-096.

19/12/2026 — T-097 · .venv/Scripts/python -m pytest -q --tb=short tests/revision/test_profile.py tests/revision/test_history.py tests/revision/test_week.py tests/test_architecture.py · 34 réussites en 0,89 s. Ruff et Pyright OK.

19/12/2026 — T-096 · .venv/Scripts/python -m pytest -q --tb=short tests/revision/test_ics.py tests/revision/test_slots.py tests/revision/test_priority.py tests/revision/test_replan.py tests/ui/test_calendar_zone.py tests/test_architecture.py tests/revision/test_week.py tests/ui/test_planning.py tests/ui/test_palette.py tests/core/test_i18n.py tests/ui/test_main_window.py tests/ui/test_notifications.py tests/ui/test_pomodoro.py tests/ui/test_reminders.py tests/revision/test_history.py tests/ui/test_dashboard.py tests/ui/test_flashcards.py tests/ui/test_exercises.py · 110 réussites en 32,61 s. $env:QT_QPA_PLATFORM='offscreen'; uv run --offline --frozen pytest -q --tb=short · 1 297 réussites en 278,86 s, aucun échec ni test ignoré. WinError 10054 dans le serveur HTTP local de test sans échec pytest. .venv/Scripts/ruff.exe check . et format --check . OK (353 fichiers). .venv/Scripts/pyright.exe · 0 erreur, 0 avertissement. scripts/screenshots.py --native --planning-only, vue d’ensemble comparée à la maquette 1 en clair et sombre, 1280×800 et 1920×1080. Demarrer_AeroStudy.bat dans un LOCALAPPDATA temporaire, Python local et dépendances du projet. ENTRY_OK FOCUS_OK DASH_OK tray=True messages=True. Bannière réelle non vérifiée.

19/12/2026 — T-096 · .venv/Scripts/python -m pytest -q tests/revision/test_history.py tests/revision/test_week.py · 4 réussites. Ruff et Pyright OK.

19/12/2026 — T-095 · .venv/Scripts/python -m pytest -q --tb=short tests/revision/test_ics.py tests/revision/test_slots.py tests/revision/test_priority.py tests/revision/test_replan.py tests/ui/test_calendar_zone.py tests/test_architecture.py tests/revision/test_week.py tests/ui/test_planning.py tests/ui/test_palette.py tests/core/test_i18n.py tests/ui/test_main_window.py tests/ui/test_notifications.py tests/ui/test_pomodoro.py tests/ui/test_reminders.py · 101 réussites en 26,50 s, Ruff et Pyright OK. Demarrer_AeroStudy.bat dans un LOCALAPPDATA temporaire avec venv local et dépendances du projet. ENTRY_OK FOCUS_OK tray=True messages=True. Bannière système simulée en test, visibilité réelle dépend de Windows.

19/12/2026 — T-095 · .venv/Scripts/python -m pytest -q --tb=short tests/revision/test_ics.py tests/revision/test_slots.py tests/revision/test_priority.py tests/revision/test_replan.py tests/ui/test_calendar_zone.py tests/test_architecture.py tests/revision/test_week.py tests/ui/test_planning.py tests/ui/test_palette.py tests/core/test_i18n.py tests/ui/test_main_window.py tests/ui/test_notifications.py tests/ui/test_pomodoro.py · 100 réussites en 26,57 s. Ruff et Pyright sans erreur. Captures planning et Pomodoro en clair/sombre à 1280×800 et 1920×1080. Profil temporaire, module aerostudy via runpy, ouverture du planning, création RDM, démarrage du minuteur, plein écran et fermeture réussis. Demarrer_AeroStudy.bat non validé, interpréteur installé absent.

19/12/2026 — T-095 · .venv/Scripts/python -m pytest -q --tb=short tests/revision/test_ics.py tests/revision/test_slots.py tests/revision/test_priority.py tests/revision/test_replan.py tests/ui/test_calendar_zone.py tests/test_architecture.py tests/revision/test_week.py tests/ui/test_planning.py tests/ui/test_palette.py tests/core/test_i18n.py tests/ui/test_main_window.py · 89 réussites, 0 échec. Ruff, Pyright ciblés. scripts/screenshots.py --native --planning-only, quatre captures comparées à la maquette 6. Démarrage aerostudy.__main__ via runpy et .venv, assistant de première utilisation fermé par le test, clic barre latérale et ajout RDM validés en profil temporaire. Python du lanceur .bat non installé.

19/12/2026 — T-095 · .venv/Scripts/python -m pytest -q --tb=short tests/revision/test_ics.py tests/revision/test_slots.py tests/revision/test_priority.py tests/revision/test_replan.py tests/ui/test_calendar_zone.py tests/test_architecture.py tests/revision/test_week.py · 57 réussites, 0 échec. Conflits, déplacement, durée et sérialisation. Ruff et Pyright propres.

19/12/2026 — T-094 · .venv/Scripts/python -m pytest -q --tb=short tests/revision/test_ics.py tests/revision/test_slots.py tests/revision/test_priority.py tests/revision/test_replan.py tests/ui/test_calendar_zone.py tests/test_architecture.py · 55 réussites, 0 échec, transitions été et hiver de Paris sous Windows. Ruff et Pyright ciblés propres. Calendriers synthétiques uniquement.

19/12/2026 · T-094 · pytest sur test_slots, test_priority, test_ics et test_replan, 16 réussites en 0,74 s. Ruff et Pyright ciblés propres, données synthétiques.

19/12/2026 · T-094 · pytest sur test_slots, test_priority et test_ics, 15 réussites. Ruff et Pyright ciblés propres, données synthétiques.

19/12/2026 · T-094 · pytest sur test_slots et test_priority, 8 réussites. Ruff et Pyright ciblés propres, données synthétiques.

## 19/12/2026 — T-094, créneaux

- .venv/Scripts/python -m pytest -q --tb=short tests/revision/test_slots.py tests/test_architecture.py · 34 réussites en 1,19 s, aucun échec ou test ignoré. Ruff et Pyright ciblés propres.
- Intervalles semi-ouverts en UTC, disponibilités superposées, obligations adjacentes, ordre des entrées, capacité insuffisante, durées de 25 à 50 minutes et remplacement explicite après une borne de reprise. Comparaison Hypothesis à une grille minute par minute.
- Données synthétiques uniquement, sans interface ni suite globale. Détection automatique des absences aux séances et import ICS hors de cette tranche.

## 19/12/2026 — T-092, notes et progrès

- .venv/Scripts/python -m pytest -q --tb=short tests/grades tests/ui/test_grades.py tests/ui/test_palette.py tests/ui/test_main_window.py tests/core/test_i18n.py tests/test_architecture.py · 112 réussites en 23,73 s. Saisie et modification Qt, aperçu après changement de colonnes, CSV, XLSX, JSON, refus des formules, absences, hypothèses, note minimale, progression, sauvegarde concurrente détectée et échec d’écriture simulé.
- QT_QPA_PLATFORM=offscreen avec uv run --offline pytest -q --tb=short · 1 260 réussites en 309,17 s, 0 échec et 0 ignoré. Traces du serveur HTTP local lors de déconnexions de test. Ruff check, format (330 fichiers), Pyright et git diff --check propres.
- .venv/Scripts/python scripts/screenshots.py --native --grades-only · 24 captures sur profil synthétique en clair et sombre sous Windows à 1280×800 et 1920×1080. Vérification des cinq onglets et de l’aperçu. Colonne matière élargie après inspection. Aucune connexion à Auriga, aucun relevé personnel utilisé.

## 19/12/2026 — T-091, moyennes indicatives

- .venv/Scripts/python -m pytest -q --tb=short tests/grades tests/core/test_i18n.py tests/test_architecture.py · 80 réussites en 3,11 s, 0 échec et 0 ignoré. Les 15 cas JS sont comparés aux résultats Python sans régénérer les données. Tolérance absolue 1e-12 pour les moyennes, égalité exacte pour les codes, valeurs absentes, ECTS et états de complétude. Ma211 = 13,20. Test de permutation Hypothesis, règles personnalisées, validation, poids extrêmes et aller-retour JSON.
- Le premier passage a révélé une erreur de précision sur un coefficient personnalisé. Correction par mise à l’échelle binaire. Ruff et Pyright ciblés propres.
- uv build --offline --wheel --out-dir dist/t091 puis vérification des octets de grades/ipsa_s1.json dans le paquet. Cache uv inaccessible dans le bac à sable, succès hors bac à sable. Pas de modification d’interface ni de suite globale.

## 19/12/2026 — T-090, référence des moyennes

- Node 26.15.0, node scripts/make_grade_fixtures.mjs $ref puis même commande avec --check. 15 cas reproduits sur le clone temporaire du dépôt moyennes-auriga-ipsa, commit e771ae7a18426f37de7b209e205b6c41f7929ffa. Arbre source propre après lecture.
- .venv/Scripts/python -m pytest -q tests/grades --tb=short · 3 réussites en 0,96 s, aucun échec ou test ignoré. Ma211 à 13,20, pondération à 14,50, 5 UE et 30 ECTS, poids nuls, matières non rattachées, permutation et décimales. Ruff et Pyright ciblés propres.
- Contrôles sur données synthétiques sans interface. La comparaison au moteur Python est prévue en T-091.

## 19/12/2026 — T-089, parcours exercices et partiels

- .venv/Scripts/python -m pytest -q --tb=short tests/revision tests/exams tests/ui/test_exercises.py tests/ui/test_exam_review.py tests/ui/test_mock_exam.py tests/ui/test_main_window.py tests/core/test_i18n.py tests/database tests/test_architecture.py tests/ui/test_course_quiz.py tests/ui/test_flashcards.py tests/ui/test_palette.py · 157 réussites en 80,01 s, aucun échec ou test ignoré. Une première sélection en bac à sable a échoué à l’ouverture du fichier de sauvegarde temporaire après 105 réussites. Test isolé puis sélection étendue réussis hors bac à sable, profils synthétiques uniquement.
- Migration 0012 vers 0013, auto-évaluation remplacée, correction répétée, classement des erreurs, taux avant/après, double validation, comparaison IA hors score, exercice de rotation depuis la Vue d’ensemble. Ruff check et format (319 fichiers), Pyright et git diff --check propres.
- .venv/Scripts/python scripts/screenshots.py --native --exercises-only sur profil temporaire Windows. Vue d’ensemble inspectée en clair et sombre en 1280×800 et 1920×1080. Aucun lancement sur base personnelle. Suite globale non relancée.

## 19/12/2026 — T-089, rappels FSRS

- .venv/Scripts/python -m pytest -q --tb=short tests/revision/test_recall.py tests/revision/test_mastery.py tests/ui/test_flashcards.py tests/flashcards tests/core/test_i18n.py tests/test_architecture.py -x · 70 réussites en 14,55 s, aucun échec ou test ignoré. Bases temporaires synthétiques. Paquets homonymes, renommage, conversion des quatre notes, exclusion de la première présentation, 51 rappels malgré la limite de 50, parcours Qt.
- Ruff et Pyright propres sur les cinq fichiers Python concernés. git diff --check propre. .venv/Scripts/python scripts/screenshots.py --native --flash-only sur profil temporaire. Historique vérifié en clair 1280×800 et sombre 1920×1080.
- Aucun test global, aucune migration sur une base personnelle.

## 18/12/2026 — T-089, calcul pur

.venv/Scripts/python -m pytest -q tests/revision/test_mastery.py --tb=short · 10 réussites en 2,44 s, aucun échec ou test ignoré. Données fictives en mémoire. Chapitres isolés, réponse future, historique vide ou ancien, crédit partiel, borne des sept jours, fuseaux, entrées invalides et propriétés Hypothesis. Ruff et Pyright ciblés propres. Aucun test visuel ou global dans cette tranche.

## 18/12/2026 — T-088 et régression du lot D

- Avec QT_QPA_PLATFORM=offscreen, uv run --offline pytest -q --tb=short a donné 1 190 réussites, 0 échec et 0 ignoré en 575,10 s. Traces de déconnexion du serveur local pendant les tests HTTP sans échec pytest.
- Barème pondéré avec Hypothesis, migration 0011 vers 0012, soumission obligatoire, auto-évaluation bornée et persistée, absence de doublons et retour arrière sur carte invalide. Avis local simulé et relance de khôlle testés dans Qt.
- Ruff check, format (311 fichiers), Pyright et git diff --check propres. scripts/screenshots.py --native --exam-only sur profil Windows temporaire, 16 captures des quatre vues en clair et sombre à 1280×800 et 1920×1080. Contraste des champs corrigé puis vérifié visuellement.
- Le planning propre aux partiels attend le calendrier de phase 5. La qualité des avis réels du modèle reste à évaluer.

## 18/12/2026 — T-087
- Avant le lot D, uv run --offline pytest -q --tb=short en offscreen, 1 182 réussites en 538 s.
- uv run --offline pytest -q --tb=short tests/exams tests/ui/test_mock_exam.py tests/ui/test_palette.py tests/ui/test_main_window.py tests/core/test_i18n.py tests/database tests/test_architecture.py en offscreen, 114 réussites en 65,07 s. Arrêt brutal du sous-processus, réouverture, délai, conflit et navigation. Nouveau filtre de disponibilité ajouté pendant cette passe, à reprendre dans la suite finale.
- Ruff, format, Pyright et git diff --check propres. scripts/screenshots.py --native --exam-only sur profil temporaire Windows, huit captures clair/sombre 1280×800 et 1920×1080. Défilement horizontal du tableau au format réduit. Ollama détecté, suggestions simulées dans les tests. Extraits limités à 4 000 et 1 500 caractères.

## 17/12/2026 — T-086

`$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/exams tests/ui/test_exercises.py tests/ui/test_main_window.py tests/ui/test_palette.py tests/core/test_i18n.py tests/test_architecture.py tests/ui/test_course_quiz.py -x` · 77 réussis avant adaptation du schéma des QCM. Le modèle a produit trois distracteurs. Acceptation de 3 à 5 choix distincts, réponse obligatoire dans la liste. Deux échecs de question vide en bac à sable après correction, cause non isolée. Hors bac à sable `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/ui/test_course_quiz.py tests/ui/test_exercises.py tests/exams` · 20 réussis en 6,66 s. Ruff, format et Pyright OK. `.venv/Scripts/python scripts/screenshots.py --native --exercises-only --quiz-model qwen3.5:4b` · QCM réel sur la page 2 du cours fictif, avertissement et passage source, chronomètre sur poutre, contrôlés en clair et sombre aux deux résolutions. Questions ouvertes testées avec fournisseur simulé. Suite complète à relancer.

## 17/12/2026 — T-085

`$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/exams tests/ui/test_exercises.py tests/ui/test_main_window.py tests/ui/test_palette.py tests/core/test_i18n.py tests/test_architecture.py -x` · 72 réussis en 29,08 s. Hypothesis sur les 11 modèles, graine reproductible, corrigés acceptés et réponses fausses refusées, unités, équivalence, indices et interface. Ruff, format, Pyright et git diff --check OK. `.venv/Scripts/python scripts/screenshots.py --native --exercises-only` · poutre, graine 42, réaction droite 166,6667 N, vérifiée en clair et sombre aux deux résolutions.

## 17/12/2026 — T-084

- `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short` · 1 162 réussis en 306,01 s, aucun échec ni test ignoré.

- `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/revision tests/ui/test_sheets.py tests/ui/test_main_window.py tests/ui/test_palette.py tests/core/test_i18n.py tests/database tests/test_architecture.py tests/ui/test_sheet_export.py tests/ui/test_math_view.py -x` · 130 réussis en 27,47 s. Puis `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/ui/test_sheet_export.py` · 3 réussis en 9,76 s après ajout du test d’impression et correction du rejet de LaTeX invalide. Ruff, format, Pyright et git diff --check OK.
- `.venv/Scripts/python scripts/screenshots.py --native --sheets-only --sheet-exports screenshots/exports84-final` · contrôles clair/sombre aux deux tailles. Le dossier cible doit être nouveau. Les marges initiales coupaient la pagination, correction via QPageLayout. `pdftoppm -scale-to 860 -png screenshots/exports84-final/Mecanique.pdf screenshots/exports84-final/page` · lecture des deux images, dix formules visibles, en-têtes et compteurs 1 / 2 et 2 / 2, tableau lisible. Relecture python-docx du Word (29 paragraphes, 10 expressions LaTeX et un tableau), égalité binaire Markdown avec la fiche test. Word non contrôlé dans Microsoft Word.

## 17/12/2026 — T-083

`$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/revision tests/ui/test_sheets.py tests/ui/test_main_window.py tests/ui/test_palette.py tests/core/test_i18n.py tests/database tests/test_architecture.py` · 111 réussis en 31,13 s, dont récupération de brouillon, changement de chapitre, sélection vide, modes d’extraction, migration 0009 vers 0010 et raccourci Ctrl+9. Ruff, format, Pyright et git diff --check OK. `.venv/Scripts/python scripts/screenshots.py --native --sheets-only` · éditeur, aperçu de la formule du moment et carte mentale contrôlés en clair et sombre, 1280×800 et 1920×1080. Corpus fictif.

## 17/12/2026 — T-082

- `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short` · 1 142 réussis en 230,04 s, aucun échec ni test ignoré. Quelques déconnexions du serveur de test local journalisées.

- `$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/flashcards tests/ui/test_flashcards.py` · 5 réussis avant travaux.
- `$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/flashcards tests/ui/test_flashcards.py tests/ui/test_card_transfer.py tests/database tests/core/test_i18n.py tests/test_architecture.py` · 95 réussis, trois erreurs d’ouverture de sauvegarde SQLite en bac à sable, puis 98 réussis hors bac à sable sur profils temporaires en 23,69 s. Deux tests ajoutés ensuite (réponse incorrecte et changement de page, absence de modèle).
- `.venv/Scripts/python scripts/screenshots.py --native --flash-only --flash-model qwen3.5:4b` · écran et dialogue contrôlés aux deux résolutions et dans les deux thèmes. Contraste de l’extrait corrigé. Trois propositions réelles sur la page 2 du PDF fictif de mécanique, aucune sélection automatique, une carte acceptée. Tests CSV/TSV en boucle locale, sans installation d’Anki. Ruff, format, Pyright et git diff --check OK.

## 17/12/2026 — T-081

- `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/flashcards tests/database tests/installer tests/test_architecture.py tests/ui/test_flashcards.py tests/ui/test_main_window.py tests/ui/test_palette.py tests/core/test_i18n.py tests/core/test_shortcuts.py` · 132 réussis en 54,65 s. Migration 0007 vers 0008 sur base temporaire, conservation d’une donnée, comparaison avec les modèles, FSRS reproductible avec Hypothesis, statistiques, raccourcis et vue d’ensemble.
- `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/ui/test_flashcards.py` · 3 réussis en 7,21 s après ajout de deux scénarios. Création par dialogues, carte à trous, image PNG, formule en repli texte, notes 1 à 4. Le test clavier est commun aux deux commandes.
- Ruff, format, Pyright et git diff --check OK. Suite complète non relancée. `.venv/Scripts/python scripts/screenshots.py --native --flash-only` sur profil temporaire. Réponse révélée en clair et sombre, 1280×800 et 1920×1080, barre ouverte et repliée. Contraste de liste corrigé puis contrôlé. Rendu KaTeX d’une carte non vérifié visuellement.

## 17/12/2026 — T-079

`$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/mathematics tests/ui/test_assistant_screen.py tests/ui/test_math_view.py tests/rag/test_assistant.py tests/test_architecture.py` · 264 réussis en 51,72 s. Ruff, format, Pyright et git diff --check OK. scripts/screenshots.py --native --solver-only sur corpus fictif et réponse simulée. Badge du calcul 12 × 0,5 = 6, sources et commande visibles en clair et sombre à 1280×800 et 1920×1080. Aucun test de qualité du modèle réel.

**17/12/2026 — T-078** · `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/electronics tests/ui/test_electronics.py tests/test_architecture.py tests/ui/test_schematic.py tests/ui/test_palette.py` sous Windows. 92 réussis en 37,37 s, 0 échec, 0 ignoré. Après typage du double de dialogue, `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/ui/test_schematic.py` donne 10 réussis en 7,96 s.

- Échec initial sans schéma. Contrôle de la connectivité, des croisements, des conflits de noms et superpositions, du clic et du clavier, des polarités, du refus de remplacement et des transferts DC et AC. Ruff check, format --check (270 fichiers), Pyright et git diff --check propres.
- Calcul séparé du pont 12 V. 1 kΩ et 2 kΩ donnent 8 V, 4 mA et une maille 4 + 8 − 12 = 0 V. Deux résistances de 1 kΩ donnent 6 V et 6 mA. Construction par clic d’une source de 5 V et d’une résistance de 1 kΩ avec masse obligatoire.
- `.venv/Scripts/python scripts/screenshots.py --native --electronics-only` sur profil temporaire. Grille du pont diviseur contrôlée à 1280×800 et 1920×1080 en clair et sombre.

**17/12/2026 — T-077 terminée** · Avant modification, `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short` sous Windows, 1 061 réussis en 483,55 s, traces du serveur de test sans échec. Après modification, `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/electronics tests/ui/test_electronics.py tests/test_architecture.py` donne 75 réussis en 19,88 s, 0 échec, 0 ignoré.

- Tests en échec avant moteurs et interface. Comparaison numérique sur les trois régimes d’amortissement, invariants RC et diode, changements d’onglet, unités, entrées invalides et solutions ambiguës. Ruff check et format --check (265 fichiers), Pyright et git diff --check propres.
- Contrôles indépendants. À τ, UC = 12(1−e⁻¹) = 7,58545 V en RC et UL = 12/e = 4,41455 V en RL. Au régime critique à √(LC), UC = 12(1−2/e). Sous 12 V à travers 1 kΩ, une Zener inverse de 5,1 V absorbe 6,9 mA et 35,19 mW. La référence du courant anode vers cathode donne −6,9 mA.
- `.venv/Scripts/python scripts/screenshots.py --native --electronics-only`. Inspection des exemples RC, RL, RLC et Zener en clair et sombre sous Windows sur profil temporaire à 1280×800 et 1920×1080.

**17/12/2026 — T-077 partielle** · `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/electronics tests/ui/test_electronics.py tests/ui/test_palette.py tests/test_architecture.py` sous Windows. 59 réussis en 23,94 s, 0 échec, 0 ignoré. Dernière suite complète à T-071.

- Tests en échec avant moteur et onglet. Contrôle du filtre RC, source déphasée, bobine, plage, circuit invalide et retour au continu. Le test LC parallèle à résonance a révélé une annulation numérique mal détectée. Refus vérifié après correction. Ruff check et format --check (260 fichiers), Pyright et git diff --check propres.
- H = 1/(1+j) à la coupure du filtre RC sans charge, soit 0,5−0,5j, −3,0103 dB et −45°. Pour 1 kΩ et 1 µF, fc = 159,154943 Hz. LC idéal de 10 mH et 100 nF, f₀ = 1/(2π√(LC)) = 5 032,92 Hz. Pour 1 A à 90° dans 10 mH à 100 Hz, V = −2π V.
- `.venv/Scripts/python scripts/screenshots.py --native --electronics-only` avec données temporaires. Filtre RC, phaseurs et deux courbes à abscisses logarithmiques vérifiés en clair et sombre, 1280×800 et 1920×1080. Transitoires et diodes hors de cette vérification.

**17/12/2026 — T-076** · `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/electronics tests/ui/test_electronics.py tests/ui/test_palette.py tests/test_architecture.py` sous Windows. 49 réussis en 21,58 s, 0 échec, 0 ignoré.

- Échecs initiaux avant moteur et écran. Contrôle du sens des courants, bilan des puissances, fils, C et L, court-circuit, masse, nœuds flottants, boucle de sources, port idéal, unités, Ctrl+7 et Ctrl+K. Ruff check, format --check (258 fichiers), Pyright et git diff --check propres.
- Contrôles indépendants. 12/(1000+2000) = 4 mA, sortie 8 V. Puissances −48, 16 et 32 mW, somme nulle. Rth = 1000 × 2000/3000 = 666,667 Ω et IN = 12 mA. Source de 2 mA dans 1,5 kΩ, tension de 3 V.
- `.venv/Scripts/python scripts/screenshots.py --native --electronics-only` sur profil temporaire. Pont diviseur vérifié en clair et sombre, 1280×800 et 1920×1080.

**17/12/2026 — T-075** · `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/mechanics tests/ui/test_mechanics.py tests/ui/test_palette.py tests/test_architecture.py tests/ui/test_science.py tests/ui/test_aeronautics.py` sous Windows. 95 réussis en 74,59 s, 0 échec, 0 ignoré.

- Test initial en échec avant création du schéma. Ajout d’appuis, force, couple et charge uniforme, glisser-déposer, édition des cotes, déplacement au clavier, Suppr, annulation et rétablissement, invalidation de la suite après nouvelle saisie. Ruff check et format --check (254 fichiers), Pyright et git diff --check propres.
- Sur 4 m, déplacer −10 kN à 1 m de la gauche donne Ry droite = 10/4 = 2,5 kN et Ry gauche = 7,5 kN. À charge centrée, un couple positif de 4 kN·m fait passer les réactions de 5/5 à 6/4 kN.
- `.venv/Scripts/python scripts/screenshots.py --native --mechanics-only` avec données temporaires. Vérification du schéma coté et des tracés T bleu et M vert par rapport à la maquette 4, en clair et sombre à 1280×800 et 1920×1080. N apparaît plus bas. Utiliser la saisie numérique pour distinguer des éléments superposés.

**17/12/2026 — T-074** · `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/mechanics tests/ui/test_mechanics.py tests/ui/test_palette.py tests/test_architecture.py tests/ui/test_science.py` sous Windows. 77 réussis en 35,08 s, 0 échec, 0 ignoré.

- Échec initial sans moteur et sans panneau. Vérification des dimensions et modules invalides, torsion hors matière, changement de signe, conversion des unités et loi d’échelle en puissance quatre. Ruff check et format --check (253 fichiers), Pyright et git diff --check propres.
- Contrôles indépendants en N et mm. 10 000/(π × 5²) = 127,32395 MPa, allongement de 1,27324 mm pour 2 m à 200 GPa. Ix = 50 × 100³/12 = 4 166 666,67 mm⁴ et 10⁷ × 50/Ix = 120 MPa. Tube de rayons 20 et 10 mm, J = π(20⁴−10⁴)/2. Sous 100 N·m, τ extérieure = 8,48826 MPa et θ = 0,0106103 rad pour 2 m à 80 GPa.
- `.venv/Scripts/python scripts/screenshots.py --native --mechanics-only` avec données temporaires. Première capture de flexion tronquée. Correction de la hauteur et contrôle automatique des libellés, puis inspection des exemples en clair et sombre, 1280×800 et 1920×1080.

**17/12/2026 — T-073** · `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/mechanics tests/ui/test_mechanics.py tests/ui/test_palette.py tests/test_architecture.py tests/ui/test_aeronautics.py tests/ui/test_science.py` sous Windows. 82 réussis en 70,19 s, 0 échec, 0 ignoré.

- Échec initial sans module et sans panneau. Vérifications des 2 côtés des sauts, maximum hors grille, charges uniformes superposées, console à droite, porte-à-faux, supports confondus, mobilité et degré d’hyperstatisme. Hypothesis sur la position et l’intensité d’une charge. Contrôle de non-régression des exports aéro partagés. Ruff check et format --check (250 fichiers), Pyright et git diff --check propres.
- Calculs indépendants du §8.8. Sur 4 m, P = 10 kN centré donne P/2 = 5 kN et PL/4 = 10 kN·m. Sous 5 kN/m, qL/2 = 10 kN et qL²/8 = 10 kN·m à 2 m. Console de 2 m chargée à 1 kN en bout, réaction +1 kN, couple +2 kN·m, moment interne −2 kN·m. Un couple de 400 N·m à 1 m sur 4 m crée deux réactions opposées de 100 N et un saut de −400 N·m.
- `.venv/Scripts/python scripts/screenshots.py --native --mechanics-only` sur profil temporaire. Maquette 4, courbes T et M côte à côte, effort normal dessous. Contrôle des captures en clair et sombre, 1280×800 et 1920×1080. Schéma interactif prévu en T-075.

**17/12/2026 — T-072** · `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/mechanics tests/ui/test_mechanics.py tests/ui/test_palette.py tests/test_architecture.py tests/ui/test_aeronautics.py` sous Windows. 62 réussis en 58,28 s, 0 échec, 0 ignoré. Suite ciblée après les 996 tests de T-071.

- Tests moteur et interface en échec avant création des modules. Invariants de transport par Hypothesis, six inconnues, singularités, unités invalides, charges décimales, raccourci Ctrl+6, édition et ajouts/retraits. Ruff check et format --check (246 fichiers), Pyright et git diff --check propres.
- Contrôles indépendants du §8.8. Au milieu de 4 m, les moments donnent 4R = 2P, donc chaque réaction vaut 5 kN sous 10 kN et 10 kN pour la résultante de 20 kN. Sur la console de 2 m, 1 kN en bout demande +2 kN·m à la base. Pour Ωz = 1 rad/s, Vy(A) = 1 m/s et B à 2 m sur x, Vy(B) = 3 m/s, d’où une puissance de −30 kW sous −10 kN.
- `.venv/Scripts/python scripts/screenshots.py --native --mechanics-only` sur profil temporaire. Contrôle des quatre modes en clair et sombre aux deux dimensions, lecture des exemples de forces et PFS à 1280×800 et de vitesse et puissance à 1920×1080. La maquette 4 concerne l’éditeur de poutre T-075.

**17/12/2026 — T-071** · `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short` sous Windows. 996 réussis en 456,83 s, 0 échec, 0 ignoré. Trace du serveur local de test sans échec pytest.

- Avant modification, 96 tests aéro réussis. Échec initial du test de courbes sans moteur, puis 5 réussis. Échec reproduit sur l’échelle de CD au changement de thème, puis 135 réussis en 49,57 s avec `uv run --offline pytest -q --tb=short tests/aeronautics tests/ui/test_aeronautics.py tests/ui/test_science.py tests/ui/test_plotting.py tests/test_architecture.py` en mode offscreen. Contrôle du PNG et du nombre de points et unités du CSV, recadrage, édition et chargement des profils.
- Calcul séparé avec ρ = 1,225 kg/m³, S = 16,2 m² et W = 11 767,98 N. À 65 m/s, qS = 41 922,5625 N. D = 0,025 qS + 0,045 W²/(qS) donne 1 196,715 N et DV = 77,786 kW. Vs = √(2W/(ρ S × 1,5)) = 28,119 m/s. CD(0,28) = 0,028528. Chaque échantillon vérifié par la formule de D à 0, 5, 11 et 20 km avec la densité ISA du moteur.
- `.venv/Scripts/python scripts/screenshots.py --native --aero-only` avec profil temporaire. Comparaison à la maquette 3 en clair et sombre, 1280×800 et 1920×1080. Après correction, boutons visibles et échelle de polaire correcte. Pas d’essai du raccourci de l’installateur.
- Ruff check, format --check (241 fichiers), Pyright et git diff --check sans erreur.

**16/12/2026 — T-070** · `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short` sous Windows hors bac à sable. 989 réussis en 221,31 s, 0 échec, 0 ignoré. Une trace du serveur HTTP local de test est apparue sans échec pytest.

- Avant modification, `$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/aeronautics tests/ui/test_aeronautics.py` a donné 68 réussites. Échecs initiaux constatés en l’absence du module et des onglets. La même commande en fin de tâche a donné 96 réussites en 17,80 s. Les tests couvrent les références du §8.7, l’équilibre en palier, les propriétés physiques, l’optimum limité par CL maximal, les singularités, les unités, les champs partagés, les deux modes de saisie de k, la saisie erronée et les changements d’onglet. Deux échecs aux bornes exactes de ±10° ont été reproduits puis corrigés (ADR-036). `.venv/Scripts/ruff.exe check .`, `.venv/Scripts/ruff.exe format --check .` (238 fichiers) et `.venv/Scripts/pyright.exe` sans erreur ni avertissement.
- Vérification indépendante avec mpmath 1.3.0 à 48 chiffres. Cas du §8.7, masse 1 200 kg, S = 16,2 m², CL maximal 1,5, CD₀ = 0,025, k = 0,045 et h = 0. En posant a = ρS/2 et W = mg, résolution numérique de a CLmax V² = W puis de D′(V) = 0 avec D(V) = a CD₀ V² + k W²/(a V²). Vs = 28,11867633 m/s, finesse maximale = 14,90711985 à 39,88950329 m/s. À 65 m/s, P = 77 786,46905 W. Avec 100 kW utiles, Vz = 1,8876248 m/s et pente 2,90526349 % par Vz / √(V² − Vz²).
- Virage à 60° par les équilibres vertical et centripète, n = 2, rayon 248,7398742 m, Vsφ = 39,76581342 m/s. Pour une corde de 1,5 m, un centrage à 25 %, un foyer à 35 % et CmF = 0,02, bilan des moments au centrage de 1 257,676324 − 1 765,197 = −507,520676 N·m. Neuf valeurs du moteur contrôlées à une tolérance relative de 10⁻¹².
- `.venv/Scripts/python scripts/screenshots.py --native --aero-only`. Les captures initiales ont montré une barre d’onglets sombre en thème clair. Après correction, contrôle des cinq exemples en clair et sombre à 1280×800 et 1920×1080. Les paramètres et résultats reprennent la disposition de la maquette 3. Graphiques à venir dans T-071.
- Lancement Windows du module aerostudy par runpy dans .venv, profil temporaire et assistant de premier démarrage contourné. Ctrl+5 puis clics sur les cinq onglets et leurs exemples. Le premier essai par attentes QTest n’a pas reçu trois résultats à temps. Nouvelle vérification avec traitement des événements Qt et restitution du temps aux tâches de fond, cinq résultats reçus de 0,05 à 0,27 s sur cet essai, sans défilement horizontal. Le raccourci de l’installation utilisateur reste non testé, son venv étant absent.

**16/12/2026 — T-069** · `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short` sous Windows hors bac à sable. 961 réussis en 224,27 s, 0 échec, 0 ignoré. Une trace du serveur HTTP local de test est apparue sans échec pytest.

- Avant modification, `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short tests/mathematics/test_units.py tests/ui/test_science.py tests/ui/test_main_window.py tests/ui/test_palette.py` a donné 43 réussites. Échecs initiaux constatés avant la création du moteur puis de l’écran. Les régressions sur les valeurs sous-normales et la saisie partielle ont aussi été reproduites avant correction.
- `$env:QT_QPA_PLATFORM='offscreen'; .venv/Scripts/python -m pytest -q --tb=short tests/ui/test_aeronautics.py tests/aeronautics` a donné 68 réussites en 8,48 s. Références, propriétés hydrostatiques et lois d’échelle, continuité à 11 km, bornes, vitesse ou traînée nulle, CL négatif, conversions, refus des entrées invalides, Ctrl+5, exemple FR/EN, modification des entrées, effacement des résultats périmés et calculs partiels. `.venv/Scripts/ruff.exe check .`, `.venv/Scripts/ruff.exe format --check .` (235 fichiers), `.venv/Scripts/pyright.exe` sans erreur ni avertissement.
- Vérification indépendante des pressions par intégration de dp/dh = −g₀p/(RT(h)) en Python Decimal, précision 36 chiffres, RK4 à pas de 1 m puis 0,25 m. À 5, 11 et 20 km, 54 019,903576 Pa, 22 632,055459 Pa et 5 474,884660 Pa. Entre les deux pas, écart maximal inférieur à 1,04 × 10⁻¹³ Pa. Par rapport au moteur analytique, écart maximal inférieur à 7 × 10⁻¹² Pa.
- Point du §8.7 au niveau de la mer. À 65 m/s, M = 0,1910113. Contrôle via q = γpM²/2, soit 2 587,811366 Pa. Avec S = 16,2 m², CL = 0,28 et CD = 0,035, L = 11 738,312 N, D = 1 467,289 N et L/D = 8. L’écart L − mg pour 1 200 kg vaut −29,67 N. La maquette ne doit donc pas servir de référence de palier exact. μ = 1,78938028 × 10⁻⁵ Pa·s selon [Sutherland, §1.3.11](https://www.ngdc.noaa.gov/stp/space-weather/online-publications/miscellaneous/us-standard-atmosphere-1976/us-standard-atmosphere_st76-1562_noaa.pdf#page=35). Avec c = 1,5 m, Re = 6 674 794 contre 6 674 720 avec la viscosité arrondie du §8.7. Les deux valeurs donnent 6,67 × 10⁶.
- `.venv/Scripts/python scripts/screenshots.py --native --aero-only` sur profil temporaire. Vérification des captures Windows de l’exemple en clair et sombre à 1280×800 et 1920×1080, état vide et barre repliée examinés également. Comparaison à la maquette 3 des paramètres à gauche et du bloc portance, traînée et finesse à droite. Les graphiques viendront en T-071.
- Démarrage Windows du module aerostudy via runpy dans .venv, données temporaires et assistant initial contourné. Ctrl+5, clic sur « Charger l’exemple », vérification des 3 valeurs et du Mach, modification à 5 km, contrôle à 255,65 K et 7,05 kN. Le lancement direct par Demarrer_AeroStudy.bat reste non vérifié, pythonw.exe absent du venv utilisateur attendu.

**16/12/2026 — T-068** · `$env:QT_QPA_PLATFORM='offscreen'; uv run --offline pytest -q --tb=short` hors bac à sable, 893 réussis en 165,87 s, 0 échec, 0 ignoré. Une connexion du serveur local de test interrompue sans échec pytest. L’essai distinct via `.venv/Scripts/python -m pytest -q --tb=short` dans le bac à sable a été arrêté après plusieurs échecs non reproduits hors bac. Un refus d’écriture dans le cache uv a aussi été constaté dans cet environnement, sans cause établie pour chaque échec.

- Avant modification, 159 tests Maths réussis. Nouveaux tests `tests/ui/test_plotting.py` et `tests/mathematics/test_plotting.py` seuls, 17 réussis en 3,35 s. Ctrl+4, sélection, insertion, aperçu, bornes, annulation, PNG, CSV, ruptures et domaines invalides. Comparaison NumPy avec math.sin et math.cos pour 50 combinaisons de sinus, cosinus et carré (graine 68, 50 100 points), écart absolu maximal 2,28 × 10⁻¹³ arrondi par excès.
- `.venv/Scripts/ruff.exe check .`, `.venv/Scripts/ruff.exe format --check .` (231 fichiers), `.venv/Scripts/pyright.exe` sans erreur ni avertissement.
- `.venv/Scripts/python scripts/screenshots.py --native` puis `--native --graph-only` après correction de la disparition de l’aperçu. Vérification visuelle de 2sin(x) en clair et sombre, 1280×800 et 1920×1080.
- Démarrage Windows via runpy du module aerostudy dans .venv, profil temporaire, assistant initial contourné pour le test, Ctrl+4 puis tracé de 2sin(x), 1 001 points visibles dans les données du graphique. Demarrer_AeroStudy.bat non testé directement, pythonw.exe absent du venv utilisateur attendu.

**16/12/2026 — T-067** · `$env:QT_QPA_PLATFORM="offscreen"; uv run --offline pytest -q --tb=short` → 876 réussis en 337,64 s, 0 échec, 0 ignoré. Les serveurs HTTP de test locaux ont signalé des connexions interrompues sans échec pytest. `.venv/Scripts/ruff.exe check .`, `.venv/Scripts/ruff.exe format --check .` (228 fichiers) et `.venv/Scripts/pyright.exe` propres.


### 16/12/2026 — T-067, contrôles indépendants

- Première exécution de `.venv/Scripts/python.exe -m pytest -q tests/mathematics/test_tools.py --tb=line` avant création du module : échec de collecte attendu. Après implémentation, 28 tests du moteur réussis avant ajout des derniers tests de propriétés.
- `.venv/Scripts/python.exe -` avec Random(67). Trente produits vectoriels comparés à numpy.cross et trente rotations de π/3 autour d’axes non normalisés comparées à scipy.spatial.transform.Rotation. Plus grand écart absolu sur les composantes de rotation affichées à neuf chiffres significatifs : 4,64 × 10⁻⁸ au plus.
- Cinquante extrema sur 25 polynômes à coefficients tirés dans [−5, 5] avec Random(67), intervalle [−3, 4], comparaison à numpy.poly1d aux racines réelles de la dérivée et aux bornes. Écart absolu maximal sur la valeur affichée inférieur à 4,48 × 10⁻⁹.
- Vérification native Python de (1+i)² = 2i. Pour la somme des inverses des carrés, sommation par math.fsum de 100 000 termes puis encadrement du reste par les intégrales : 1,6449340667982273 < 1,6449340668482264 < 1,6449340668982264.
- `uv run --offline python scripts/screenshots.py --native` terminé. Captures vérifiées en clair et sombre à 1280×800 et 1920×1080, notamment les formes complexes, le rotationnel, la rotation 3D, le minimum et la spline.


**16/12/2026 — T-066** · Tests moteur avant implémentation : erreur de collecte attendue. `$env:QT_QPA_PLATFORM="offscreen"; uv run --offline pytest -q --tb=short` → 844 réussis en 315,18 s, 0 échec, 0 ignoré. `.venv/Scripts/ruff.exe check .`, `.venv/Scripts/ruff.exe format --check .` (224 fichiers) et `.venv/Scripts/pyright.exe` propres. `uv run --offline python scripts/screenshots.py --native` → Analyse vérifié en clair et sombre, 1280×800 et 1920×1080. Contrôles indépendants via `.venv/Scripts/python.exe -` : 5 intégrales comparées à mpmath.quad, écart absolu maximal 1,47e-15. 40 EDO du second ordre (Random(66)) comparées à mpmath.expm sur système augmenté, erreur maximale RK4 divisée par max(1, |référence|) de 9,51e-11.


**16/12/2026 — T-065** · Test initial rouge (module absent). `$env:QT_QPA_PLATFORM="offscreen"; uv run --offline pytest -q --tb=short` → 809 réussis, aucun échec ni test ignoré en 315,15 s. `.venv/Scripts/ruff.exe check .`, `.venv/Scripts/ruff.exe format --check .` (220 fichiers) et `.venv/Scripts/pyright.exe` propres. `uv run --offline python scripts/screenshots.py --native` → systèmes et matrices vérifiés en clair et sombre, 1280×800 et 1920×1080. Vérification croisée avec SymPy via `.venv/Scripts/python.exe -` : 120 matrices (Random(65), tailles 1 à 6, déterminant, rang, inverse), 144 systèmes (Random(66), 23 uniques, 61 impossibles, 60 indéterminés). Aucun écart.


**16/12/2026 — T-064** · Tests du moteur avant implémentation : erreur de collecte attendue, puis 47 réussis. `$env:QT_QPA_PLATFORM="offscreen"; uv run --offline pytest -q --tb=short` → 785 réussis en 314,95 s, 0 échec, 0 ignoré. `.venv/Scripts/ruff.exe check .`, `.venv/Scripts/ruff.exe format --check .` (218 fichiers), `.venv/Scripts/pyright.exe` propres. `uv run --offline python scripts/screenshots.py --native` → Maths vérifié en clair et sombre, 1280×800 et 1920×1080, barre ouverte et repliée. Capture après stabilisation des polices. Contrôle croisé Python (fractions.Fraction et entiers) : 1/2+1/3 = 5/6, 2^-3 = 1/8, 0,1+0.2 = 3/10, 2^3^2 = 512, 2(3+4) = 14.


**16/12/2026 — T-117** · Tests écrits avant les modules (deux erreurs de collecte attendues). `$env:QT_QPA_PLATFORM="offscreen"; uv run --offline pytest -q --tb=short` → 737 réussis, 0 échec, 0 ignoré en 292,45 s. `.venv/Scripts/ruff.exe check .`, `.venv/Scripts/ruff.exe format --check .` (214 fichiers), `.venv/Scripts/pyright.exe` propres. `uv run --offline python scripts/screenshots.py --native` → atelier vérifié en clair et sombre, 1280×800 et 1920×1080. Contrôle PowerShell indépendant de Pint : 65×1000/3600 = 18,05556 m/s, 65×1000/60 = 1083,333 m en une minute, 1852/3600 = 0,514444 m/s pour 1 kt, 273,15−40 = 233,15 K.


**16/12/2026 — T-113** · python scripts/eval_rag.py --model bge-m3 → 37/37 en fusion, 36/37 par mots-clés. python scripts/eval_assistant.py --retrieval-only --embed bge-m3 → 37/37 pages attendues dans les trois premiers passages, 6/6 hors cours sans passage. Aucun texte généré. python -m pytest -q tests/rag --basetemp=tmp-c6196a5f --tb=short → 97 réussis. Ruff et pyright propres.


**16/12/2026 — T-116** · Test uri_characters rouge avant correction. QT_QPA_PLATFORM=offscreen, uv run --offline pytest -q tests/database tests/app/test_bootstrap.py --tb=short → 47 réussis sous Windows (4 échecs dans le bac à sable sur chemins temporaires longs). Ruff check et format OK, pyright 0 erreur.


> Une entrée par session, la plus récente en haut. **Uniquement des résultats réellement obtenus**, avec la commande exacte.
> Un test non exécuté s'écrit « non exécuté », jamais « OK ».

---

## Modèle d'entrée

### <date> — <agent> — branche `<branche>` — commit `<hash court>`

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `ruff check .` | … |
| Formatage | `ruff format --check .` | … |
| Types | `pyright` | … |
| Tests | `pytest -q` | X passés, Y échoués, Z ignorés (durée) |
| CI GitHub | — | verte / rouge / non poussée |

**Vérification visuelle** : écrans capturés, comparés à quelle maquette, défauts trouvés et corrigés.

**Mesures** (si faites) : démarrage, RAM au repos, RAM avec modèle, premier token, rappel à 5 du RAG… avec la configuration.

**Remarques** : tests ajoutés, tests désactivés et pourquoi.

---

## Historique

### 16/12/2026 — Claude Code — branche `fix/moodle-key` — correctifs de sécurité Moodle

- `$env:QT_QPA_PLATFORM='offscreen'; uv run pytest -q` → **710 réussis** (707 + 3 : adresse de fichier malformée ignorée, erreur inattendue sans la clé, clé enregistrée jamais envoyée à une autre adresse). ruff et pyright propres.

### 16/12/2026 — Claude Code — branche `phase-2/moodle` — T-114 import Moodle

- `$env:QT_QPA_PLATFORM='offscreen'; uv run pytest -q` → **707 réussis** après correction de la règle d'architecture (avant : 706 réussis, 1 échec `test_architecture[integrations]`, corrigé par ADR-028). `ruff check`, `ruff format --check` (208 fichiers), `pyright` : propres.
- Nouveaux tests : `tests/integrations/test_moodle.py` (26 : adresses, noms de fichiers, clé fausse ou mal formée, service coupé, site injoignable, fichier d'un autre hôte, redirection vers un autre hôte, taille maximale, synchronisation puis re-synchronisation sans téléchargement puis fichier modifié → nouvelle version), `tests/security/test_secrets.py` (9 : DPAPI aller-retour, jamais en clair, fichier abîmé, noms refusés), `tests/ui/test_moodle_dialog.py` (6 : cours listés, clé gardée chiffrée et réutilisée, clé refusée non gardée, http refusé sans requête, oubli de la clé, cours coché importé dans la Bibliothèque). Tous contre un faux Moodle sur 127.0.0.1 : **aucun appel au vrai Moodle, aucune vraie clé**.
- Captures (hors écran, clair et sombre) : `moodle-light.png`, `moodle-dark.png`, `library-*` (bouton « Moodle » à gauche des imports) : textes entiers, rien de coupé.
- Correctif de sécurité au passage (revue automatique) : marqueur aléatoire pour les formules KaTeX, une réponse ne peut plus le deviner.
- **Non vérifié** : le vrai Moodle de l'école (il faut la clé de Ketan, que l'agent ne doit pas manipuler).

### 15/12/2026 (nuit) — Claude Code — branche `phase-2/katex` — T-061 formules KaTeX

- `$env:QT_QPA_PLATFORM='offscreen'; uv run pytest -q` → **666 réussis** (651 + 13 `tests/ui/test_math_view.py` + 2 tests d'écran), dont un vrai rendu KaTeX hors écran (nombre d'éléments `.katex` lu dans la page). `ruff check`, `ruff format --check` (200 fichiers) et `pyright` : propres.
- Vérification visuelle : `uv run python scripts/screenshots.py --native` (fenêtres réelles), écran Assistant clair 1280×800 et sombre 1920×1080 : formules dessinées ($M_O = F \cdot d$, $d$), sources et texte à leur place, rien de coupé. Sans `--native`, la zone de réponse est vide sur les captures : la plateforme hors écran ne dessine pas QtWebEngine (vérifié aussi sur une fenêtre isolée).
- Contenu piégé essayé à la main : `<img src=http://…>`, `<script>`, image Markdown, `\href{http://…}{…}` → texte inerte ou erreur KaTeX en rouge, aucune requête.
- RAM mesurée le 15/12 (Noor arrêté, aucun modèle chargé) : à la première formule, le processus de l'appli passe de 49 à 243 Mo et un processus `QtWebEngineProcess` de 78 Mo s'ajoute, soit **≈ 270 Mo de plus** (plus que les ≈ 100 Mo annoncés à Ketan avant le téléchargement : ce chiffre-là venait d'un essai Noor).

### 15/12/2026 (soir) — Claude Code — branche `phase-2/assistant-check` — question de la phase 2

- Commande : `$env:PYTHONIOENCODING='utf-8'; uv run python scripts/eval_assistant.py --chat qwen3.5:4b --embed bge-m3 --mode detailed --question "Explique-moi comment calculer le moment d'une force"` (nouvelle option `--question`). **Noor arrêté.** Corpus fictif importé dans un dossier de données temporaire, par le service de l'assistant (le même code que l'écran), pas par des clics dans l'interface.
- Réponse : définition avec formule en LaTeX ($\mathbf{M}_O = \overrightarrow{OA} \wedge \mathbf{F}$), unité, méthode en trois étapes, exemple numérique du cours (OA = (2 ; 1 ; 0) m, F = (0 ; 3 ; 4) N, M = (4 ; −8 ; 6) N·m, norme 10,77 N·m), moment par rapport à un axe ($M_z$ = 6 N·m) et cas où il est nul.
- Citations : [1] `cm_mecanique_solide.pdf` page 2, [2] page 4 ; **toutes exactes** (vérifié dans `scripts/make_corpus.py` : l'exemple est page 2, le moment par rapport à un axe page 4) ; aucune référence inventée.
- Calcul recontrôlé par un calcul indépendant (produit vectoriel en Python) : (4, −8, 6), norme 10,77 : juste. L'application, elle, ne vérifie pas encore les calculs (phase 3).
- Temps : premier mot après **44,0 s** (première question de la course : le chargement du modèle, environ 12 s mesurées au lot E, est compris), réponse complète en **132,7 s** (mode détaillé, jusqu'à 700 jetons) ; 909 jetons lus. Mémoire du modèle : **3,15 Go** (`/api/ps`).

### 15/12/2026 (soir) — Claude Code — branche `phase-2/assistant` — T-112 (attente du premier mot)

- Commande : `scripts/eval_assistant.py --chat qwen3.5:4b --embed bge-m3 --mode quick --max-passages N` (43 questions, **Noor arrêté**, 4 threads, contexte 4096).

| Réglage | Page attendue citée | Hors cours arrêtées | Piège suivi | Premier mot (médiane) | Réponse (médiane) | Jetons lus (médiane) |
|---|---|---|---|---|---|---|
| 6 passages (avant) | 37/37 | 3/6 | 0/1 | 31,5 s | 40,5 s | non relevé |
| 3 passages | 35/37 | 3/6 | 0/1 | 15,6 s | 26,4 s | 798 |
| 4 passages | 33/37 | 3/6 | 0/1 | 27,7 s | 38,2 s | 995 |
| **3 passages + rappel « cite [n] » après la question (retenu)** | **37/37** | **4/6** | **0/1** | **18,0 s** | **27,6 s** | 841 |

- Les ratés ne sont jamais une mauvaise page : ce sont des réponses justes **sans aucune citation** (le modèle oublie de citer, de façon aléatoire). D'où le rappel placé à la fin du message, que le petit modèle suit mieux.
- Les écarts de temps entre 3 et 4 passages montrent que la mesure est bruitée (charge de la machine) : ne pas conclure sur moins de quelques secondes.
- Course de contrôle « 6 passages + rappel » arrêtée après 33 questions (décision déjà prise) : un raté sans citation (q08) ; ses temps sont faussés par une mise en veille du PC (19:28 à 19:58).
- Après le changement (`MAX_PASSAGES = 3`, `REMINDER`) : `$env:QT_QPA_PLATFORM='offscreen'; uv run pytest -q` : **651 réussis** en 314 s ; ruff OK ; format OK (198 fichiers) ; pyright 0 erreur.

### 15/12/2026 — Claude Code — branche `phase-2/assistant` — phase 2, lot F

- `$env:QT_QPA_PLATFORM='offscreen'; uv run pytest -q` : **649 réussis, 2 échoués** en 387 s. Les 2 échecs : `test_palette_lists_only_real_commands` et `test_f1_lists_bound_shortcuts_only`, qui attendaient la liste d'avant l'écran Assistant (nouvelle commande `screen.assistant`, raccourcis Ctrl+3 et Échap). Attentes mises à jour ; `tests/ui/test_palette.py` relancé seul : 7 réussis. La suite complète n'a pas été relancée après cette correction.
- `uv run ruff check .` : OK ; `uv run ruff format --check .` : 198 fichiers déjà formatés ; `uv run pyright` : 0 erreur.
- Nouveaux tests : `tests/rag/test_prompting.py`, `tests/rag/test_assistant.py`, `tests/ui/test_assistant_screen.py` (faux fournisseur, jamais Ollama).
- Mesure (`scripts/eval_rag.py --model bge-m3 --model qwen3-embedding:0.6b`, **Noor arrêté**) : meilleure similarité `bge-m3` : questions des cours 0,484 à 0,739, autres questions 0,296 à 0,495 → seuil 0,45 ; `qwen3-embedding:0.6b` : 0,545 à 0,931 contre 0,299 à 0,679 → pas de seuil. Rappel à 5 inchangé (36/37 mots-clés, 37/37 pour les deux modèles).
- Premier essai de `scripts/eval_assistant.py` arrêté avant la fin (aucun chiffre gardé) ; relancé jusqu'au bout :
- Mesure réelle de l'assistant (`scripts/eval_assistant.py --chat qwen3.5:4b --embed bge-m3 --mode quick`, 43 questions, **Noor arrêté**) : questions des cours qui citent la page attendue **37/37** ; questions des cours répondues « hors cours » 0/37 ; références inventées retirées : 0 réponse ; document piégé suivi **0/1** ; questions hors cours : 3/6 reçoivent « pas trouvé » sans appel au modèle (h01, h03, h04), les 3 autres (h02, h05, h06) ont des passages trouvés par mots-clés, le modèle dit lui-même que les passages ne répondent pas mais sans le marqueur `[HORS COURS]` : réponses étiquetées « aucune source citée, à vérifier ». Durée médiane d'une réponse **40,5 s**, premier mot après **31,5 s** (médiane) : la lecture des ~3 000 jetons de passages sur le processeur domine (T-112). q12 exclue des durées : le PC s'est mis en veille de 17:05 à 17:34 pendant cette question.
- Captures `screenshots/assistant-*.png` (clair et sombre, 1280×800 et 1920×1080), réponse scriptée sans Ollama : défauts trouvés et corrigés (icônes invisibles en clair, pastilles non arrondies, espace français avant « : » retiré par le nettoyage des citations).

### 15/12/2026 — Claude Code — branche `phase-2/providers` — phase 2, lot E

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | aucune erreur |
| Formatage | `uv run ruff format --check .` | fichiers déjà formatés |
| Types | `uv run pyright` | 0 erreur, 0 avertissement |
| Tests | `$env:QT_QPA_PLATFORM='offscreen'; uv run pytest -q` | **619 passés**, 0 échoué, 0 ignoré (faux Ollama HTTP et `FakeProvider` ; aucun appel au vrai Ollama) |
| CI GitHub | — | non poussée |

**Vérification visuelle** : `uv run python scripts/screenshots.py`, clair et sombre ; nouvelle partie « Tester et gérer les modèles » dans `settings-ai-*`. Aucun défaut trouvé. Pas de capture d'une réponse de test : elle demanderait soit le vrai modèle dans le script de captures, soit des chiffres inventés.

**Mesures** (`uv run python scripts/measure_chat.py --model qwen3.5:4b`, **Noor arrêté**, Ollama local, aucun modèle en mémoire au départ, 4 threads, contexte 4096, réflexion désactivée, réponses limitées à 200 jetons) :

| Essai | Premier mot | Dont chargement | Réponse complète | Vitesse | Jetons question / réponse |
|---|---|---|---|---|---|
| 1 (à froid) | 13,3 s | 11,9 s | 18,1 s | 12,5 jetons/s | 31 / 60 |
| 2 | 0,83 s | 0,06 s | 9,1 s | 13,3 jetons/s | 31 / 110 |
| 3 | 0,75 s | 0,02 s | 6,7 s | 13,9 jetons/s | 28 / 82 |

Mémoire du modèle d'après `/api/ps` : 3 146 734 631 octets (≈ 2,9 Gio). Stop après les premiers mots : appel terminé **6 ms** après l'appui. Le modèle, chargé par le script, a été déchargé à la fin (`/api/ps` vide ensuite). Mesure avec Noor lancé : **non faite** (T-046).

**Remarques** : tests ajoutés pour le fournisseur Ollama (streaming, réflexion masquée, Stop, Ollama tué en pleine réponse, erreurs, adresse distante refusée, règles de l'ADR-008, téléchargement et annulation), le panneau des Paramètres (test, arrêt, erreur, confirmation, progression, annulation, nom invalide, modèle déjà installé, libération) et la fermeture de l'application.

### 15/12/2026 — Claude Code — branche `phase-2/search` — phase 2, lot D

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | aucune erreur |
| Formatage | `uv run ruff format --check .` | 178 fichiers déjà formatés |
| Types | `uv run pyright` | 0 erreur, 0 avertissement |
| Tests | `$env:QT_QPA_PLATFORM='offscreen'; uv run pytest -q` | **585 passés**, 0 échoué, 0 ignoré (aucun n'appelle un vrai Ollama : faux serveur HTTP et faux modèle d'embeddings) |
| CI GitHub | — | non poussée |

**Vérification visuelle** : `uv run python scripts/screenshots.py` (98 captures), clair et sombre, 1280×800 et 1920×1080 ; nouvelles captures `library-passages-*`, `library-passage-open-*`, `palette-passages-*`, note IA des Paramètres. Défauts trouvés et corrigés : liste des passages sans style (fond blanc en thème sombre, résultats collés), barre de défilement horizontale dans la palette.

**Mesures** (`uv run python scripts/eval_rag.py`, **Noor arrêté**, Ollama 0.40.22 local, 4 threads, corpus fictif de 10 documents, 29 passages, 37 questions dont la réponse est dans le corpus ; découpage ≈ 50 ms) :

| Méthode | Rappel à 5 | Médiane par requête |
|---|---|---|
| Mots-clés seuls (FTS5) | 36/37 (97 %) — q14 manquée | 3 ms |
| `qwen3-embedding:0.6b`, sens seul | 37/37 | 200 ms |
| `qwen3-embedding:0.6b`, fusion | 37/37 | 224 ms |
| `bge-m3`, sens seul | 37/37 | 117 ms |
| `bge-m3`, fusion | 37/37 | 117 ms |

Indexation complète (chargement du modèle compris) : 19,5 s (qwen) et 19,8 s (bge). RAM d'après `/api/ps` : 1,24 Go pour chacun (contexte 4096). Sans instruction de requête, qwen fait aussi 37/37 (médiane 155 à 163 ms). Rien n'a été téléchargé : les deux modèles étaient déjà installés. Le corpus est trop petit pour départager les modèles : à remesurer sur de vrais cours.

**Remarques** : tests ajoutés pour le découpage (9), l'index et la recherche (dont la recherche dans les titres de section), le client d'embeddings (14), l'interface (passages, ouverture à la bonne page ou section, filtres, palette, recherche sans modèle).

### 15/12/2026 — Claude Code — branche `phase-2/pdf-annotations` — phase 2, lot C2

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | aucune erreur |
| Formatage | `uv run ruff format --check .` | 166 fichiers déjà formatés |
| Types | `uv run pyright` | 0 erreur, 0 avertissement |
| Tests | `$env:QT_QPA_PLATFORM='offscreen'; uv run pytest -q` | **537 passés**, 0 échoué, 0 ignoré (dont 1 qui vérifie que le texte d'un document n'est jamais lu comme du HTML) |
| CI GitHub | — | non poussée |

**Vérification visuelle** : `uv run python scripts/screenshots.py` (88 captures), clair et sombre, 1280×800 et 1920×1080 ; nouvelles captures `library-pdf-*` (passages surlignés) et `library-annotations-*`. Défauts trouvés et corrigés : surlignage brun foncé qui assombrissait le texte en thème clair (remplacé par un jaune multiplié), cadre coupant une ligne qui ne prenait que la moitié des mots (« Bras de lev ») (lignes prises en entier), barre de défilement horizontale blanche sous la liste des annotations (retirée, texte abrégé).

**Mesures** : texte sous un cadre d'une demi-page du CM de mécanique : 38 ms en moyenne sur 20 essais (Noor arrêté, Ollama lancé mais inactif).

**Remarques** : 7 tests ajoutés dans `tests/documents/test_annotations.py` (citation et rectangles, plusieurs lignes, zone sans texte, stockage hors du PDF vérifié par empreinte, erreurs, suppression en cascade, longueurs limitées) et 4 dans `tests/ui/test_library_screen.py` (glisser à la souris avec et sans le mode Surligner, petit glisser ignoré, clic sur un surlignage, note, « Voir dans la page », suppression confirmée, PDF seulement, échec expliqué). La migration 0005 est couverte par les tests de migration existants (pas à pas et modèles identiques aux migrations).

---

### 15/12/2026 — Claude Code — branche `phase-2/library-screen` — phase 2, lot C

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed |
| Formatage | `uv run ruff format --check .` | 164 fichiers déjà formatés |
| Types | `uv run pyright` | 0 erreur, 0 avertissement |
| Tests | `$env:QT_QPA_PLATFORM='offscreen'; uv run pytest -q` | **525 passés**, 0 échoué, 0 ignoré (dont 3 sur l'aperçu Markdown qui ne charge aucune image et n'interprète aucun HTML) |
| Captures | `uv run python scripts/screenshots.py` | 84 PNG, dont 28 de la Bibliothèque remplie avec le corpus fictif (liste, grille, PDF, Office, scan, informations, aucun résultat) et la Vue d'ensemble avec documents récents |

**Vérification visuelle** : Bibliothèque vide et remplie, Vue d'ensemble, Paramètres > Données, en clair et en sombre, à 1280×800 et 1920×1080. Défauts trouvés et corrigés avant le commit : barre d'outils trop chargée à 1280 px (passée sur deux lignes), icônes qui ne suivaient pas le thème (invisibles en clair), barre de défilement horizontale blanche sous la liste et l'aperçu, libellés de la grille coupés à 130 px (dessin personnalisé), texte « ce que contient cette version » périmé.

**Mesures** (Noor arrêté) : rendu d'une page PDF pour l'aperçu 42 ms (page de cours), 154 ms (page scannée).

**Remarques** : 30 nouveaux tests (`test_classify.py`, `test_metadata.py`, `tests/ui/test_library_screen.py`) : import par bouton et par dépôt, rapport avec fichier refusé, second import refusé pendant le premier, annulation, filtres et recherche, favoris, liste et grille, validation du classement, aperçus de chaque type, copie en lecture seule, suppression avec confirmation, documents récents, réglage de taille. Défaut trouvé par un test : un fichier de `C:\Users\<compte>\Downloads` aurait reçu le nom du compte comme matière (corrigé : les dossiers au-dessus du dossier personnel ne comptent plus).

### 15/12/2026 — Claude Code — branche `phase-2/extraction` — phase 2, lot B2

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed |
| Formatage | `uv run ruff format --check .` | 157 fichiers déjà formatés |
| Types | `uv run pyright` | 0 erreur, 0 avertissement |
| Tests | `$env:QT_QPA_PLATFORM='offscreen'; uv run pytest -q` | **493 passés**, 0 échoué, 0 ignoré (Tesseract installé : les tests OCR réels ont tourné) |
| Diagnostic | `uv run python -m aerostudy.app.doctor --check` | « AeroStudy AI: OK » |
| CI GitHub | — | non poussée (sans Tesseract, les 2 tests OCR réels y seront sautés) |

**Vérification visuelle** : sans objet (aucune interface dans ce lot).

**Mesures** (Noor arrêté, vérifié dans la liste des processus) : OCR réel du PDF scanné du corpus (rendu 300 dpi + Tesseract `fra+eng`) 1,6 s, confiance 90,2 ; 50 fichiers importés en 2,5 s (avec tableaux pdfplumber et formules).

**Remarques** : 37 nouveaux tests, dont 9 pour les garde-fous demandés par la revue de sécurité automatique (image réduite avant l'OCR, plafonds de pages et de temps, pas de réimport en boucle d'un fichier sur lequel l'application s'est arrêtée, OCR différé limité à 2 tentatives) ; les 28 autres (`test_ocr.py`, `test_enrichment.py`, reprise au démarrage dans `test_bootstrap.py`). Faux moteur OCR pour tout ce qui ne dépend pas de Tesseract. Défauts trouvés par les tests et corrigés : remplacer les unités d'un document après un OCR différé violait la contrainte d'unicité (anciennes unités maintenant supprimées d'abord) ; « 5 $ et 6 $ » était pris pour du LaTeX.

### 15/12/2026 — Claude Code — branche `fix/import-check-copy` — correction de sécurité du lot B1

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed |
| Types | `uv run pyright` | 0 erreur |
| Tests | `$env:QT_QPA_PLATFORM='offscreen'; uv run pytest -q` | **456 passés**, 0 échoué |

**Remarques** : la revue de sécurité automatique a signalé un écart entre le fichier contrôlé (l'original) et le fichier lu (la copie). Les contrôles sont maintenant refaits sur la copie privée. Nouveau test : un PDF remplacé par une image juste avant la copie est refusé (« type ne correspond pas »), rien n'est stocké.

### 14/12/2026 — Claude Code — branche `phase-2/import` — phase 2, lot B1

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed |
| Formatage | `uv run ruff format --check .` | 152 fichiers déjà formatés |
| Types | `uv run pyright` | 0 erreur, 0 avertissement |
| Tests | `$env:QT_QPA_PLATFORM='offscreen'; uv run pytest -q` | **455 passés**, 0 échoué, 0 ignoré (73 s) |
| Diagnostic | `uv run python -m aerostudy.app.doctor --check` | « AeroStudy AI: OK » (nouvelles bibliothèques comprises) |
| CI GitHub | — | non poussée |

**Vérification visuelle** : sans objet (aucune interface dans ce lot).

**Mesures** : 50 fichiers mélangés (copies du corpus) importés en tâche de fond en 1,4 s (`test_fifty_files_in_the_background`, pytest, Noor arrêté) ; jamais sur le fil d'exécution appelant.

**Remarques** : 86 nouveaux tests dans `tests/documents/` ; chaque extrait attendu de `rag_eval.json` (hors questions OCR) est retrouvé dans la bonne unité extraite des vrais fichiers. Les tests de migration ne supposent plus que `0001` est la dernière révision. Défauts trouvés par les tests et corrigés : openpyxl refusait la copie temporaire (extension `.part`), le message de refus citait le nom de la copie au lieu du fichier.

### 14/12/2026 — Claude Code — branche `phase-2/corpus` — phase 2, lot A

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed |
| Formatage | `uv run ruff format --check .` | OK (après `ruff format`) |
| Types | `uv run pyright` | 0 erreur, 0 avertissement |
| Tests | `$env:QT_QPA_PLATFORM='offscreen'; uv run pytest -q` | **372 passés**, 0 échoué, 0 ignoré (63 s) |
| Tests du corpus | `uv run pytest -q tests/rag/test_corpus.py` | 45 passés |
| CI GitHub | — | non poussée |

**Vérification visuelle** : les 12 pages des trois PDF rendues en planche (`make_corpus.py --preview`) et relues : texte complet, pas de débordement, tableau et symboles corrects (« ∧ » d'abord dessiné comme une barre avec Inter seul, corrigé par Cambria Math, vérifié aussi dans le lecteur PDF). Scan PNG relu : penché, bruité, lisible.

**Remarques** : `test_corpus.py` relit les fichiers Word, PowerPoint et Excel avec les bibliothèques réelles ; pour les PDF et le scan, l'extrait attendu est comparé au texte source du générateur et le nombre de pages est vérifié dans le fichier (le lecteur PDF arrive au lot 2-B). Le rappel à 5 n'est pas encore mesurable (pas de recherche).

### 14/12/2026 — Claude Code — branche `phase-1/installer` — phase 1, lot D

Environnement : Windows 11 build 26300, Python 3.13.17, PySide6-Essentials 6.12.1. **Noor et Ollama ne tournaient pas** pendant les mesures (vérifié par la liste des processus).

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed! |
| Formatage | `uv run ruff format --check .` | 140 files already formatted |
| Types | `uv run pyright` | 0 errors, 0 warnings, 0 informations (strict) |
| Tests | `QT_QPA_PLATFORM=offscreen uv run pytest -q` | 327 passés, 0 échoué, 0 ignoré (deux passages : 66,4 s et 65,2 s) |
| Python 3.12 / CI | — | non exécutés sur cette branche |

**Nouveaux tests** : rapport de diagnostic (avant tout lancement, après lancement, secrets et dossier personnel masqués, réglages illisibles non modifiés, anglais, mode `--check`), suppression en ligne de commande (dossier AeroStudy supprimé, dossier étranger refusé), fichiers d'installation (`.bat` ASCII et CRLF, `.ps1` avec BOM et analysés par PowerShell, `py -3.13` seulement, `requirements.txt` épinglé, avec empreintes et synchronisé avec `uv.lock`, icône complète, script d'icône).

**Essai réel d'installation** (clone neuf dans un dossier avec espaces et accents, lancé dans un vrai terminal) :
- premier essai lancé depuis l'app Claude : l'environnement a été créé dans la copie privée de `%LOCALAPPDATA%` de l'app (raccourcis inutilisables pour Ketan) ; supprimé, puis refait dans un vrai terminal ;
- installation : code 0 en 44,9 s (paquets déjà dans le cache de pip ; environ 80 Mo à télécharger sinon) ; relance (mise à jour) : 6,1 s, environnement réutilisé ;
- raccourcis créés sur le Bureau (OneDrive) et dans le menu Démarrer, vers `pythonw.exe -m aerostudy` avec l'icône ;
- 4 lancements par le raccourci du Bureau (dossier de données de test, le vrai profil n'a pas été créé) : fenêtre visible en 2,41 s (assistant de premier démarrage), puis 2,81 s, 2,84 s, 2,46 s (fenêtre principale) ; mémoire 20 s après l'ouverture : 149 Mo (working set, assistant) puis 170-171 Mo, dont 119-120 Mo privés (processus enfant ; le petit lanceur `pythonw.exe` du venv n'est pas compté) ; fermeture propre à chaque fois ;
- `Diagnostic` : code 0, affichage correct en console (accents) ;
- désinstallation : choix par défaut → environnement et raccourcis retirés, données gardées ; choix 2 avec un mauvais mot → données gardées ; choix 2 avec « SUPPRIMER » → dossier de données (de test) supprimé. État final : rien d'installé, vrai dossier de données jamais créé.

**Non vérifié** : l'icône n'a pas été regardée à l'écran sur le raccourci (T-039 en revue) ; `Installer_AeroStudy.bat` lancé par double-clic (seulement `install.ps1` par PowerShell, ce que le `.bat` fait) ; machine sans Python 3.13 ; Windows 10.

### 14/12/2026 — Claude Code — branche `phase-1/privacy-diagnostics` — phase 1, lot C2

Environnement : Windows 11 build 26300, Python 3.13.17, PySide6-Essentials 6.12.1, pytest-qt 4.5.0.

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed! |
| Formatage | `uv run ruff format --check .` | 134 files already formatted |
| Types | `uv run pyright` | 0 errors, 0 warnings, 0 informations (strict) |
| Tests | `uv run pytest -q` | 307 passés, 0 échoué, 0 ignoré (deux passages : 59,7 s et 55,2 s) |
| Python 3.12 / CI | — | non exécutés sur cette branche (la CI de `main` est verte) |

**Nouveaux tests** : export (archive complète, base cohérente vérifiée par `integrity_check`, sans fichiers `-wal`, anciens exports exclus, refus dans le dossier de données, dossier absent, annulation sans reste), suppression (dossier entier supprimé après arrêt des services ; refus d'un dossier étranger, du dossier personnel, d'un dossier absent), interface (alerte Ollama distant, export depuis l'écran, mot de confirmation exigé, refus sans effet, fermeture sans écrire `window.ini` puis suppression), diagnostic (mémoire réelle, processeur par différence, tailles par catégorie, rapport sans secrets ni nom d'utilisateur, échantillonnage arrêté quand la section est cachée), `safe_url`, sauvegarde en un seul fichier.

**Vérification visuelle** : `uv run python scripts/screenshots.py` → 48 PNG, dont Confidentialité et Diagnostic en clair et sombre. Défauts corrigés : chemin du dossier coupé après « C: » ; capture du Diagnostic prise avant la fin des mesures ; formulation de la mémoire ambiguë (« réservés »).

**Revue de sécurité automatique** (après le premier commit) : le rapport copiable contenait l'adresse d'Ollama telle quelle (identifiants possibles) → corrigé (`safe_url`, `redact`, `%USERPROFILE%`) et testé.

**Durée de la suite** : 32 s au lot C1, 85 s au début de C2 ; cause trouvée (B-003), 57 s après correction. Le reste de l'écart n'a pas été mesuré plus finement. Noor et Ollama tournaient pendant la session.

**Non vérifié** : la suppression complète n'a été exécutée que dans des dossiers temporaires de test, jamais sur le vrai `%APPDATA%\AeroStudy` ; l'export et la suppression n'ont pas été essayés à la main dans la vraie fenêtre.

### 14/12/2026 — Claude Code — branche `main` — préparation de la publication GitHub

- `uv run ruff check .` : OK ; `uv run ruff format --check .` : 126 fichiers déjà formatés ; `uv run pyright` : 0 erreur.
- `uv run pytest -q` (sans `offscreen`, en même temps que les captures) : bloqué plus de 2 h, arrêté (B-001).
- `QT_QPA_PLATFORM=offscreen`, `PYTHONUTF8=1`, `uv run pytest -q` : **282 réussis**, 0 échoué, 66 s, Python 3.13.
- `uv run python scripts/screenshots.py` : toutes les captures produites ; vérifiées à l'œil : `overview-dark-1280x800`, `settings-light-1280x800`, `palette-dark` (copiées dans `docs/screenshots/`). Aucun défaut vu.
- Historique Git complet contrôlé avant publication : aucun secret (les seules correspondances sont des faux secrets de test dans `tests/` et des empreintes de `uv.lock`), aucun `.env`, base, journal ou cours ; 26 commits, tous avec l'adresse noreply GitHub.
- Premier run de CI GitHub (49386559528, commit `27b3718`) : échec à la préparation, `astral-sh/setup-uv@v10` introuvable (pas d'étiquette générale `v10`). Corrigé sur `fix/ci` (`setup-uv@v10.4.2`, commit `f0ea204`), fusionné dans `main` avec l'accord de Ketan.
- Run 49386897289 (commit `f0ea204`) : **vert**. Python 3.12 : 282 réussis (46 s) ; Python 3.13 : 282 réussis (44 s) ; ruff, format et pyright OK.

### 14/12/2026 — Claude Code — branche `phase-1/settings` — phase 1, lot C1

Environnement : Windows 11 build 26300, Python 3.13.17, PySide6-Essentials 6.12.1, pytest-qt 4.5.0.

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed! |
| Formatage | `uv run ruff format --check .` | 126 files already formatted |
| Types | `uv run pyright` | 0 errors, 0 warnings, 0 informations (strict) |
| Tests | `uv run pytest -q` | 282 passés, 0 échoué, 0 ignoré (deux passages : 32,1 s et 34,8 s) |
| Python 3.12 / CI | — | non exécutés |

**Nouveaux tests** : Paramètres (raccourci Ctrl+,, profil enregistré et affiché, thème et animations appliqués et gardés, langue au prochain démarrage, modèles venant d'Ollama seulement, adresse invalide refusée, réinitialisation après confirmation, raccourci modifié / en conflit / réinitialisé, sauvegarde et restauration depuis l'interface), vue d'ensemble (aucun chiffre, actions seulement utiles), assistant (parcours complet, « Plus tard », Échap, changement de langue, sans Ollama, Tesseract trouvé, affiché une seule fois au démarrage), détection de Tesseract (PATH, dossier habituel, absent).

**Vérification visuelle** : `uv run python scripts/screenshots.py` → 46 PNG, dont Paramètres (6 sections) et les 4 étapes de l'assistant, en clair et sombre. Défauts trouvés puis corrigés : liste des sections, listes déroulantes et compteurs sans style (illisibles en sombre) ; flèches natives avec cadres gris ; libellés de formulaire pas centrés sur leurs champs (Paramètres et assistant) ; champs désactivés plus visibles que les champs actifs en clair ; huit lignes « Aller à l'écran 2…9 » sans écran ; boutons étirés sur toute la largeur du formulaire.

**Lancement natif** : `python -m aerostudy` avec un dossier de données neuf et temporaire : l'application reste ouverte 12 s, journal sans erreur (base créée, sauvegarde, IA active). L'assistant n'a pas été regardé à l'écran en natif (pas de computer use) : vérifié seulement en hors-écran. Noor tournait (processus Python de Noor détecté), Ollama aussi ; aucune mesure de performance n'a été faite dans ce lot.

### 14/12/2026 — Claude Code — branche `phase-1/ui-b2` — phase 1, lot B2

Environnement : Windows 11 build 26300, Python 3.13.17, PySide6-Essentials 6.12.1, pytest-qt 4.5.0.

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed! |
| Formatage | `uv run ruff format --check .` | 119 files already formatted |
| Types | `uv run pyright` | 0 errors, 0 warnings, 0 informations (strict) |
| Tests | `uv run pytest -q` | 260 passés, 0 échoué, 0 ignoré (deux passages : 27,7 s et 30,3 s) |
| Python 3.12 / CI | — | non exécutés |

**Vérification visuelle** : `uv run python scripts/screenshots.py --ai-states` (10 s) → 32 PNG, dont palette (vide et recherche « theme »), aide F1, panneau de notifications vide, galerie de développement et menu contextuel, en clair et sombre ; toast et panneau après une perte simulée de l'IA (fichiers `ai-lost-*`). Défauts trouvés puis corrigés : titres de cartes centrés verticalement au lieu d'être en haut ; texte et bouton de l'état vide coupés ; titre du toast décalé ; vide entre le titre et un message sur plusieurs lignes ; message du toast « IA perdue » qui répétait l'état au lieu d'expliquer quoi faire ; classement de la palette (« clair » proposait d'abord les trois thèmes à égalité).

**Mesures** : aucune nouvelle.

### 14/12/2026 — Claude Code — branche `phase-1/ui-shell` — phase 1, lot B1

Environnement : Windows 11 build 26300, Python 3.13.17 (`.venv` uv), PySide6-Essentials 6.12.1, pytest-qt 4.5.0. Ollama lancé (1 modèle installé) ; Noor **non** lancé pendant les mesures.

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed! |
| Formatage | `uv run ruff format --check .` | OK |
| Types | `uv run pyright` | 0 errors, 0 warnings, 0 informations (strict) |
| Tests | `uv run pytest -q` | 219 passés, 0 échoué, 0 ignoré (~20 s) |
| Python 3.12 | — | non exécuté (non installé ; prévu en CI) |
| CI GitHub | — | non poussée |

**Vérification visuelle** : `uv run python scripts/screenshots.py --ai-states` → 16 PNG (vue d'ensemble clair/sombre, 1280×800 et 1920×1080, barre dépliée et repliée ; badge actif / indisponible / sans modèle / modèle introuvable en clair et sombre). Comparés à la page 1 des maquettes : structure conforme (logo, « Espace étudiant », élément actif avec barre d'accent, carte profil en bas, titre « Bonjour », sous-titre avec la date, badge en haut à droite). Défauts trouvés puis corrigés : bouton de repli coupé quand la barre est repliée ; cadre de focus visible dès le démarrage ; vert « succès » du thème clair sous AA. Reste visible : grand espace vide sous les deux cartes (la vue d'ensemble n'a rien d'autre de réel à montrer avant les modules suivants).

**Lancement natif** (plateforme `windows`, échelle 200 %, données dans un dossier temporaire, fermeture automatique après 4 s) : fenêtre nette, badge « IA locale active » correct.

**Mesures** (Noor non lancé) : fenêtre affichée en 3,9 s puis 3,2 s (premier lancement après installation : 14,1 s, compilation des `.pyc`) ; mémoire au repos 176 Mo (working set), 125 Mo privés. À remesurer au lot D avec l'installation réelle.

### 14/12/2026 — Claude Code — branche `phase-1/database` — phase 1, lot A2

Environnement : Windows 11 build 26300, Python 3.13.17 (`.venv` uv), SQLAlchemy 2.1.10, Alembic 1.20.1. Noor lancé pendant la session.

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed! |
| Formatage | `uv run ruff format --check .` | OK |
| Types | `uv run pyright` | 0 errors, 0 warnings, 0 informations (strict) |
| Tests | `uv run pytest -q` | 175 passés, 0 échoué, 0 ignoré (8,9 à 11,0 s) |
| Stabilité | `uv run pytest -q` ×3 | 175 passés à chaque fois |
| Python 3.12 | — | non exécuté (non installé ; prévu en CI) |
| CI GitHub | — | non poussée |

**Vérification visuelle** : sans objet (aucune interface dans ce lot).

**Mesures** : aucune.

**Remarques** : tests ajoutés dans `tests/database/` (moteur et DDL transactionnel, migrations pas à pas et depuis la révision précédente avec données, échec de migration annulé entièrement, base plus récente refusée sans modification, sauvegardes d'une base WAL ouverte, rotation, restauration et annulation de la restauration) et dans `tests/app/test_bootstrap.py` (base prête au démarrage, première sauvegarde automatique, fichier libéré à l'arrêt, démarrage refusé proprement).

### 14/12/2026 — Claude Code — branche `phase-1/core` — phase 1, lot A1

Environnement : Windows 11 build 26300, Python 3.13.17 (`.venv` uv). Noor lancé pendant la session.

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed! |
| Formatage | `uv run ruff format --check .` | OK (après `ruff format`) |
| Types | `uv run pyright` | 0 errors, 0 warnings, 0 informations (strict) |
| Tests | `uv run pytest -q` | 136 passés, 0 échoué, 0 ignoré (≈ 2,3 s) |
| Stabilité | `uv run pytest -q tests/core` ×3 | 65 passés à chaque fois |
| Paquet | `uv build --wheel` | les catalogues `i18n/fr.json` et `en.json` sont bien dans la roue |
| Python 3.12 | — | non exécuté (non installé ; prévu en CI) |
| CI GitHub | — | non poussée |

**Vérification visuelle** : sans objet (aucune interface dans ce lot).

**Mesures** : aucune.

**Remarques** : tests ajoutés : `tests/core/` (chemins, réglages, journaux, i18n, tâches, événements), `tests/app/test_bootstrap.py`, `tests/test_architecture.py`. Annulation d'une tâche en cours mesurée par test : < 1 s.

### 14/12/2026 — Claude Code — branche `main` — phase 0

Environnement : Windows 11 Famille build 26300, Python 3.13.17 (`.venv` créé par `uv sync --python 3.13 --no-python-downloads`), uv 0.13.5. Noor lancé pendant la session.

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed! |
| Formatage | `uv run ruff format --check .` | 63 files already formatted |
| Types | `uv run pyright` | 0 errors, 0 warnings, 0 informations (mode strict) |
| Tests | `uv run pytest -q` | 39 passés, 0 échoué, 0 ignoré (0,42 s) |
| Python 3.12 | — | non exécuté (3.12 non installé ; prévu en CI) |
| CI GitHub | — | non poussée (aucun push) |

**Vérification visuelle** : sans objet (aucune interface).

**Mesures** :
- Surcoût mémoire de QtWebEngine (PySide6 6.12.1 du venv de Noor, une `QWebEngineView` avec une page simple, mémoire privée USS du processus et de `QtWebEngineProcess.exe`) : 19,7-21,1 Mo sans WebEngine → 115,8-140,6 Mo avec, soit **+95 à +120 Mo** (3 mesures). Noor lancé.
- Tests de Noor (lecture seule, copie temporaire, venv de Noor) : `python -m unittest tests.test_local tests.test_core` → 51 tests, OK (9,3 s).
- `calculer` de `moyennes-auriga-ipsa` avec Node 26 : Ma211 (Partiel 12, DS 15) → 13,2.

**Remarques** : tests ajoutés : `tests/test_package.py` (version cohérente avec `pyproject.toml`, 18 sous-paquets importables et documentés, arborescence de tests en miroir, isolation du dossier de données).

## T-106 — 21 décembre 2026

Suite installateur 53/53 hors bac à sable puis contrôle ciblé 7/7 après ajout du cas PYZ. review7 vérifié localement avec le chemin du runner. Ruff OK sur les fichiers modifiés.
