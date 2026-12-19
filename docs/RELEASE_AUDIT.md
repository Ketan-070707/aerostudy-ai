# Audit de prépublication du 19 décembre 2026

**Décision proposée : conserver la version en validation locale.** Ne pas présenter le paquet comme une version stable. Le périmètre analysé avant la correction de capture se termine au commit 1e95356, toutes les références visibles du dépôt local incluses.

## Historique et données

Inventaire par `git rev-list --objects --all` puis lecture de chaque objet avec `git cat-file --batch`. Les 158 commits, 1 280 arbres et 1 539 blobs ont été inventoriés. Les contrôles de contenu portent sur les commits et blobs. Les branches distantes absentes, objets inaccessibles et archives de services externes ne sont pas couverts.

- Recherche de préfixes de clés courants, blocs de clés privées, affectations de secrets, adresses électroniques et chemins utilisateur Windows. Les valeurs d’exemple des tests de journalisation et du faux Moodle, les chemins fictifs du test de classement et l’URL négative du test Moodle expliquent les alertes examinées. Les adresses trouvées dans les commits sont des adresses de non-réponse. Aucun secret opérationnel identifié par ces règles.
- Aucun nom de fichier correspondant aux extensions de base, certificat privé, journal, fichier .env ou aux noms settings.json et noor_api.json dans cet inventaire. Le dossier dist et les profils de test ne font pas partie du commit.
- Inspection visuelle des captures de documentation. L’ancienne image overview-dark-1280x800.png contient un chemin de profil Windows. Remplacement dans la version actuelle par le tableau de bord sur données fictives. **Le chemin reste dans les anciens commits.** Décider avec le mainteneur du traitement de cet historique avant publication. Aucune réécriture automatique.
- Les documents Office du corpus portent le créateur AeroStudy AI — corpus fictif. Le PPTX conservait un nom issu du modèle de présentation. Le générateur et la version courante utilisent désormais le créateur du corpus. Seul docProps/core.xml diffère dans le conteneur. Contrôler les anciennes versions. L’inventaire contient aussi des PDF de test et des maquettes. Revoir visuellement les documents et confirmer leurs droits de diffusion. La recherche par motifs ne remplace ni l’OCR ni une revue des versions binaires historiques.

## Dépendances et paquet

La licence du dépôt est MIT selon ADR-005. Les noms des dépendances directes de pyproject.toml figurent dans [le registre des licences](THIRD_PARTY_LICENSES.md). Les notices Inter, Lucide et KaTeX sont présentes dans les ressources. Ce pointage ne valide pas les licences de toutes les bibliothèques transitives, notamment les DLL Qt et le contenu de Qt WebEngine, les codecs et les modèles optionnels. Vérifier les notices à joindre au dossier effectivement distribué. Les poids Whisper restent hors dépôt et hors paquet de validation.

Le [contrôle Windows](../installer/PACKAGE.md) a démarré le binaire local et les 14 écrans avec un profil temporaire. La migration de la version de schéma précédente et la sauvegarde ont été contrôlées dans un test séparé. Il reste à faire l’installation puis la mise à jour sur un compte Windows propre. Vérifier particulièrement les fuseaux ICS non intégrés, les tracés, la synthèse, le rendu des formules et les modules chargés à la demande. Le workflow manuel n’a pas été exécuté sur GitHub.

## Conditions restantes

- [ ] Valider les fichiers historiques contenant des chemins ou métadonnées nominatives.
- [ ] Vérifier les droits des ressources et les notices embarquées.
- [ ] Relire les guides et vérifier la voix sur matériel réel.
- [ ] Réussir les tests de tous les écrans et le scénario Windows propre, puis vérifier la CI sur les deux versions de Python.
- [ ] Obtenir l’accord explicite de Ketan pour la publication.
