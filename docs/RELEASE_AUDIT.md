# Audit de prépublication du 19 décembre 2026

**Décision proposée : conserver la version en validation locale.** Ne pas présenter le paquet comme une version stable. Le périmètre analysé se termine au commit d282ae5, toutes les références visibles du dépôt local incluses.

## Historique et données

Inventaire par `git rev-list --objects --all` puis lecture de chaque objet avec `git cat-file --batch`. Les 167 commits, 1 339 arbres et 1 620 blobs ont été inventoriés. Les contrôles de contenu portent sur les commits et blobs. Les branches distantes absentes, objets inaccessibles et archives de services externes ne sont pas couverts.

- Recherche de préfixes de clés courants, blocs de clés privées, affectations de secrets, adresses électroniques et chemins utilisateur Windows. Les valeurs d’exemple des tests de journalisation et du faux Moodle, les chemins fictifs du test de classement et l’URL négative du test Moodle expliquent les alertes examinées. Les adresses trouvées dans les commits sont des adresses de non-réponse. Aucun secret opérationnel identifié par ces règles.
- Aucun nom de fichier correspondant aux extensions de base, certificat privé, journal, fichier .env ou aux noms settings.json et noor_api.json dans cet inventaire. Le dossier dist et les profils de test ne font pas partie du commit.
- Inspection visuelle des captures de documentation. L’ancienne image overview-dark-1280x800.png contient un chemin de profil Windows. Remplacement dans la version actuelle par le tableau de bord sur données fictives. **Le chemin reste dans les anciens commits.** Décider avec le mainteneur du traitement de cet historique avant publication. Aucune réécriture automatique.
- Les documents Office du corpus portent le créateur AeroStudy AI — corpus fictif. Le PPTX conservait un nom issu du modèle de présentation. Le générateur et la version courante utilisent désormais le créateur du corpus. Seul docProps/core.xml diffère dans le conteneur. Contrôler les anciennes versions. L’inventaire contient aussi des PDF de test et des maquettes. Revoir visuellement les documents et confirmer leurs droits de diffusion. La recherche par motifs ne remplace ni l’OCR ni une revue des versions binaires historiques.

## Dépendances et paquet

La licence du dépôt est MIT selon ADR-005. Les noms des dépendances directes de pyproject.toml figurent dans [le registre des licences](THIRD_PARTY_LICENSES.md). Les notices Inter, Lucide et KaTeX sont présentes dans les ressources. Ce pointage ne valide pas les licences de toutes les bibliothèques transitives, notamment les DLL Qt et le contenu de Qt WebEngine, les codecs et les modèles optionnels. Vérifier les notices à joindre au dossier effectivement distribué. Les poids Whisper restent hors dépôt et hors paquet de validation.

Le premier dossier dist/AeroStudy reste local. Les 14 caches des migrations y contiennent un chemin de profil Windows. Le [contrôle Windows](../installer/PACKAGE.md) refuse désormais les fichiers .pyc. Le dossier reconstruit dist/review1/AeroStudy a passé deux contrôles du binaire, hors écran et en mode natif. Le test traite la migration de la version de schéma précédente, sa sauvegarde, le premier démarrage, les 14 écrans, des calculs SymPy et SciPy, un tracé, les exports CSV et PNG, le changement d’heure et le rendu KaTeX. Sur 3 924 fichiers, aucun .pyc ni occurrence du chemin de profil de compilation recherché en UTF-8 ou UTF-16LE avec les séparateurs testés. Cette recherche ne couvre pas les données compressées.

La seconde construction, dist/review2/AeroStudy, inclut les libellés de bibliothèque corrigés et la collecte intégrée des notices. Elle a réussi le contrôle natif. Les deux fichiers de traduction sont identiques aux sources, les inventaires de notices des deux constructions sont identiques. Même recherche de chemins sur les 3 924 fichiers de review2, aucune correspondance ni cache .pyc. Le dossier review2 reste réservé à la validation locale.

Le dossier NOTICES de review1 contient 142 fichiers de notices et un inventaire de 47 distributions Python. Le module de compatibilité py.py appartient à la distribution pytest. Aucun module _pytest dans la table PYZ reconstruite. Il reste 72 noms de binaires hors distributions Python à qualifier. Les roues PySide6 et Shiboken fournissent uniquement la référence commerciale dans leurs répertoires de licences. Vérifier les composants Qt effectivement présents, notamment Charts, DataVisualization, Quick3D, VirtualKeyboard, WebEngine et Chromium, les codecs dont avcodec-63, les bibliothèques liées et les obligations de chaque composant avant diffusion. Les fichiers collectés ne constituent pas une validation des droits.

La construction **review3** inclut la correction B-012 et la notice CC0 de PyQtGraph. Contrôle du binaire réussi avec un profil temporaire. Sur ses 3 925 fichiers, aucun .pyc ni chemin correspondant à la recherche précédente. L’inventaire contient 143 notices et 47 distributions Python. Les 517 fichiers natifs correspondent aux entrées COLLECT et à leurs empreintes. Parmi eux, 445 sont associés à une distribution Python via RECORD et 72 restent à identifier séparément. Trois copies de VCRUNTIME140.dll présentent trois empreintes différentes. Les 307 binaires sous PySide6 restent à examiner, y compris les modules chargés indirectement. Le contrôle des octets ne tranche pas les questions de redistribution.

Le script d’installation Python a réussi deux passages sans raccourci sous PowerShell 7 sur ce PC. Base fictive 0012 inchangée pendant la réinstallation, puis sauvegarde 0012 et fiche conservée sous 0013 via Demarrer_AeroStudy.bat. Cet essai n’emploie pas deux versions distribuées de l’application. Il reste à faire l’installation puis la mise à jour sur un compte Windows propre, à écouter la synthèse et à confirmer les autres parcours manuels. Le workflow manuel n’a pas été exécuté sur GitHub.

## Conditions restantes

- [ ] Valider les fichiers historiques contenant des chemins ou métadonnées nominatives.
- [ ] Vérifier les droits des ressources et les notices embarquées.
- [ ] Relire les guides et vérifier la voix sur matériel réel.
- [ ] Réussir les tests de tous les écrans et le scénario Windows propre, puis vérifier la CI sur les deux versions de Python.
- [ ] Obtenir l’accord explicite de Ketan pour la publication.
