# Audit de prépublication du 20 décembre 2026

**Décision proposée** — garder AeroStudy en validation locale. La revue de l’historique s’arrête au commit `c4f2827`. Le paquet review7 inclut B-018 de `4ce56d4` ainsi que les corrections d’interface B-015 à B-017 de `c81d723`. Les contrôles visuels portent sur les sources. Le démarrage et la reprise ont été vérifiés avec le binaire.

## Historique et données

L’inventaire par `git rev-list --objects --all` puis `git cat-file --batch` couvre les 176 commits, 1 387 arbres et 1 706 blobs accessibles via les références locales. Les contrôles de contenu portent sur les commits et les blobs. Ils excluent les références distantes absentes, les objets inaccessibles et les archives de services externes.

- Les recherches de préfixes de clés, clés privées, affectations de secrets, adresses électroniques et chemins utilisateur Windows n’ont identifié aucun secret opérationnel. Les valeurs d’exemple des tests de journalisation et du faux Moodle, les chemins fictifs des tests de classement et de contrôle du paquet Windows et l’URL négative du test Moodle expliquent les alertes examinées. Les adresses trouvées dans les commits sont des adresses de non-réponse.
- Aucun nom repéré pour une base, un certificat privé, un journal, un fichier .env, settings.json ou noor_api.json. Les dossiers dist et les profils de test sont exclus de Git.
- Parmi les six versions de fichiers PDF, cinq sont lisibles avec PDFium, soit 19 pages. Aucun chemin de profil Windows ou courriel détecté dans le texte extractible et les métadonnées. Le sixième est le fichier volontairement tronqué du corpus de test. L’analyse ne couvre ni les images scannées par OCR ni les données compressées arbitraires.
- Les quatre chemins Office représentent six versions distinctes. Les fichiers DOCX, XLSX et PPTX valides portent le créateur du corpus. Aucun lien externe, chemin local ou courriel repéré dans les XML examinés. Les miniatures des trois formats correspondent aux modèles locaux, sans coordonnées GPS détectées. Le faux DOCX est un fichier texte volontairement invalide.

Les métadonnées des sept PNG, deux GIF et une icône ICO de l’historique ont été examinées avec Pillow. Pas de champ EXIF d’auteur, GPS, commentaire utilisateur, propriétaire ou numéro de série détecté, ni de chemin de profil Windows ou courriel dans les champs textuels examinés. Cette vérification exclut les pixels, notamment le chemin visible sur l’ancienne capture. Aucun nouveau blob binaire ni chemin du profil de compilation détecté dans les objets ajoutés depuis `71846a0`.

### Deux fichiers encore présents sur les branches distantes

Le 20 décembre, `git ls-remote --heads origin main preview/aerostudy-revision` a confirmé les révisions `7c3d1b1` et `68cfd9b`. Sur les deux branches, `git ls-tree` donne les mêmes objets que lors de l’introduction des deux fichiers ci-dessous. La correction locale n’est donc pas encore visible sur ces branches. Le succès de la CI sur `7c3d1b1` concerne uniquement cette révision.

Après accord de Ketan, deux branches dédiées ont été poussées sans modifier les branches cibles. Les demandes de fusion sont en brouillon.

| Cible | Correctif | Contrôles Windows |
|---|---|---|
| `main` à `7c3d1b1` | [PR #1](https://github.com/Ketan-070707/aerostudy-ai/pull/1) · `67df9f0` | [CI #1](https://github.com/Ketan-070707/aerostudy-ai/actions/runs/50614991607) |
| `preview/aerostudy-revision` à `68cfd9b` | [PR #2](https://github.com/Ketan-070707/aerostudy-ai/pull/2) · `4113a2b` puis `52451a6` | [CI #2](https://github.com/Ketan-070707/aerostudy-ai/actions/runs/50615812177) |

Les deux CI ont réussi sur Python 3.12 et 3.13 sous Windows. Par version, 491 tests réussis sur la PR #1 et 1 244 sur la PR #2. Deux tests OCR ignorés par exécution faute de Tesseract ont réussi sur le poste local. Ces résultats concernent les correctifs, pas la branche complète de livraison.

Chaque correctif retire la capture signalée et ses références dans les deux README, conserve les six diapositives du fichier de test et fixe le dernier auteur dans le générateur. Après l’échec du test de prévisualisation sans Tesseract sur preview, Ketan a également autorisé les deux libellés OCR français et anglais sur la PR #2. Aucune fusion, réécriture, ni publication de la version complète. Après la revue de Ketan, contrôler à nouveau les deux branches cibles et traiter séparément les versions historiques.

| Fichier | Introduction | Correction | Exposition résiduelle |
|---|---|---|---|
| `docs/screenshots/overview-dark-1280x800.png` | `27b3718` | `b2a2930` | Un ancien écran montre un chemin de profil Windows. La capture de la branche locale utilise un tableau de bord fictif. |
| `tests/fixtures/corpus/diaporama_rdm_traction.pptx` | `f08f4de` | `b2a2930` | Le champ lastModifiedBy du modèle apparaît dans 118 commits locaux. Le générateur et le fichier courant utilisent l’auteur générique du corpus. |

Décider avec le mainteneur du traitement des anciennes versions. L’historique est conservé. Revoir visuellement les pièces binaires, confirmer les droits des maquettes et des documents et refaire l’inventaire sur la référence retenue pour diffusion.

## Dépendances et paquet

La licence du dépôt est MIT selon ADR-005. Toutes les dépendances directes de pyproject.toml sont nommées dans [le registre des licences](THIRD_PARTY_LICENSES.md). Les notices Inter, Lucide et KaTeX sont présentes. Les modèles Whisper sont exclus de Git et du paquet.

### Candidat local

**[review7](../installer/PACKAGE.md)** contient 1 139 fichiers, soit 671 615 845 octets. Vérification SHA-256 intégrale et contrôle de démarrage réussis. Les deux traductions sont identiques aux sources de `4ce56d4`. Par rapport à review6, cinq empreintes changent, celles des deux traductions, de l’exécutable, de base_library.zip et de l’inventaire des notices. La bibliothèque WebEngine est inchangée. Sur le profil de test, la mise à jour conserve review6 et laisse la base intacte. Le raccourci pointe vers le nouveau binaire vérifié.

### Référence de comparaison

**[review6](../installer/PACKAGE.md)** contient 1 139 fichiers, soit 671 615 826 octets. Par rapport à review5, seules les empreintes de l’exécutable, de base_library.zip et de l’inventaire des notices ont changé. Les 146 notices et les 243 fichiers natifs correspondent aux entrées contrôlées. L’inventaire relie 215 binaires à leurs distributions par RECORD, 27 à Python et un à PyInstaller. Les 47 distributions de review4 restent représentées. Les 23 fichiers natifs retirés comprennent les greffons Qt facultatifs de clavier virtuel, de profilage QML et de lecture FFmpeg. Les trois copies de VCRUNTIME140.dll présentent des empreintes distinctes.

Aucun .pyc autonome ni occurrence du profil de compilation dans la recherche UTF-8 et UTF-16LE avec séparateurs Windows, obliques ou antislashs doublés. Contrôle supplémentaire sur 14 entrées du conteneur PyInstaller, 3 526 modules PYZ et 154 membres ZIP décompressés. Les autres encodages, profils, contenus graphiques et formats de compression ne sont pas couverts.

Sur ce PC, le contrôle natif a réussi. Le script `Install-AeroStudy.ps1 -LocalOnly` a mis à jour review5 vers review6 dans un profil de test isolé. Empreinte de la base identique avant et après installation, ancienne version conservée, nouvelle cible du raccourci vérifiée. Après démarrage et fermeture normale du nouvel exécutable, vérification des deux fiches, du document, des réglages et de la sauvegarde 0012.

Le [contrôle Windows](../installer/PACKAGE.md) vérifie le premier démarrage, les 14 écrans, la migration 0012 vers 0013 et sa sauvegarde, les fuseaux ICS, SymPy, SciPy, un tracé, les exports CSV et PNG ainsi que KaTeX dans WebEngine. La nouvelle vérification injecte un caractère accentué dans Qt, recherche un moteur de synthèse SAPI ou WinRT et vérifie la disponibilité du lecteur multimédia sans jouer de son ni ouvrir le micro. Ce contrôle ne teste ni la disposition physique du clavier ni la qualité vocale.

### Constructions précédentes à conserver hors diffusion

| Dossier local | Observation |
|---|---|
| `dist/AeroStudy` | 14 caches de migrations contenant un chemin de profil. Le contrôle refuse désormais les fichiers .pyc. |
| `review1` et `review2` | 3 924 fichiers par dossier, 142 notices et 47 distributions. Aucun cache ou chemin détecté par la recherche. Libellés de bibliothèque corrigés dans review2. |
| `review3` | Correction B-012, 3 925 fichiers et 143 notices, dont le texte CC0 des palettes PyQtGraph. Parmi 517 binaires, 445 provenaient des roues et 72 avaient une autre origine. Les 44 DLL Windows collectées via le PATH d’un autre logiciel ont motivé B-013. |
| `review4` | B-013 corrigé. PATH isolé et retrait des ressources QML inutilisées. 1 159 fichiers, 694 293 186 octets, 143 notices et 266 binaires dont 238 issus des roues, 27 de Python et un de PyInstaller. Des extensions Qt facultatives restaient présentes. |
| `review5` | 1 139 fichiers, 671 613 439 octets. Mise à jour depuis review4 et réinstallation vérifiées. Version antérieure aux correctifs B-015 à B-017. |

L’installation Python a réussi deux passages sans raccourci sous PowerShell 7 sur ce PC. Base fictive 0012 inchangée pendant la réinstallation, sauvegarde 0012 et fiche conservée sous 0013 via Demarrer_AeroStudy.bat. Pour le paquet autonome, installation de review3 et mise à jour vers review4 dans un profil de test. Ancienne version, deux fiches, fichier, profil et sauvegarde conservés. Sur review5, une copie de manifeste avec une empreinte erronée pour l’exécutable a été refusée sans changement de la base ni du raccourci de test. La réinstallation valide a conservé la cible et les données. Le workflow manuel n’a pas été exécuté sur GitHub.

### Contrôle de la livraison du 20 décembre

Les 1 139 chemins et empreintes SHA-256 de `AeroStudy-files.json` correspondent aux fichiers de review6. Le contrôle porte sur l’intégrité du dossier par rapport au manifeste local. La [revue des attributions Qt WebEngine](THIRD_PARTY_LICENSES.md#vérification-de-la-redistribution-de-review6) reste ouverte. Aucune diffusion du paquet Windows à ce stade.

### Vérification locale des sources exportées

Deux extractions de `git archive --format=zip c4f2827` contiennent les 527 fichiers suivis, sans historique Git. Chaque environnement Windows a été préparé séparément avec `uv sync --locked`. Les rapports XML contiennent les mêmes 1 430 identifiants de test. Ruff, le formatage de 409 fichiers et Pyright ont réussi dans les deux copies. Le lancement sur GitHub Actions et le test du paquet sur un compte Windows vierge restent à faire.

| Python | Réussis | Échecs | Erreurs | Ignorés |
|---|---:|---:|---:|---:|
| 3.12.15 | 1 430 | 0 | 0 | 0 |
| 3.13.17 | 1 430 | 0 | 0 | 0 |

## Conditions restantes

- [ ] Arbitrer les deux fichiers historiques avec Ketan et vérifier le dernier état Git avant diffusion.
- [ ] Confirmer les droits des ressources, les notices et les sources correspondantes, y compris les composants natifs de Qt WebEngine, Chromium et les bibliothèques liées.
- [ ] Relire les guides, terminer la recette manuelle des écrans et tester la voix au casque.
- [ ] Essayer l’installation et la mise à jour sur un compte Windows vierge, puis vérifier la CI distante sur les deux versions de Python.
- [ ] Obtenir l’accord explicite de Ketan pour la publication.
