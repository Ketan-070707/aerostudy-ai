# Paquet Windows de validation

La construction produit un dossier PyInstaller pour Windows x64. Distribuer un exécutable seul ne fonctionnerait pas. Les DLL de Qt, les données de l’application et les migrations doivent rester avec lui. La dictée et l’interruption par microphone sont réservées à l’environnement Python avec l’option voice. Les modèles Ollama, Tesseract et les données de l’utilisateur ne font pas partie du paquet.

## Installer ou mettre à jour le candidat local

Utiliser le dossier complet de la construction vérifiée, avec `AeroStudy/`, `AeroStudy-files.json` et `Install-AeroStudy.ps1` côte à côte. Pour tester la version validée le 20 décembre sans toucher au menu Démarrer, ouvrir PowerShell 7 dans **dist/review6**, puis exécuter la commande suivante.

```powershell
.\Install-AeroStudy.ps1 -LocalOnly
```

Le raccourci local se trouve dans `%LOCALAPPDATA%\Programs\AeroStudy AI\AeroStudy AI (Windows).lnk`. Sans `-LocalOnly`, le raccourci est créé dans le menu Démarrer du compte courant. Conserver la même option lors des mises à jour. Respecter les restrictions d’exécution du poste. L’exécutable peut aussi être lancé depuis son dossier complet. Aucun Python système n’est requis pour utiliser ce paquet.

Fermer l’application avant une mise à jour. Les fichiers sont vérifiés et copiés dans un dossier de version séparé. Le raccourci change uniquement après réussite du contrôle de démarrage de la copie installée. Une interruption peut laisser un répertoire temporaire sous `versions`. Les anciennes versions sont conservées. Les réglages, documents, fiches et sauvegardes restent dans le profil AeroStudy. Un ancien programme peut refuser une base déjà migrée. Consulter les sauvegardes avant tout retour en arrière.

Le manifeste détecte des écarts de contenu. Obtenir l’ensemble des fichiers auprès d’une source de confiance. Le candidat reste destiné aux essais locaux, sans publication.

## Construire

Dans un checkout dédié, depuis la racine du dépôt sous PowerShell avec Python 3.13 et uv, exécuter chaque commande après réussite de la précédente.

```powershell
uv sync --locked
uv pip install --only-binary :all: pyinstaller==6.22.3
.\installer\build_windows.ps1
.\installer\check_windows.ps1
```

Le script refuse de remplacer un dossier dist/AeroStudy existant. Pour comparer deux versions, passer le même paramètre, par exemple `-BuildId review6`, à la construction et au contrôle. Le nouveau dossier est alors dist/review6/AeroStudy. Garder les sorties de construction sous build/package pour examiner les dépendances embarquées.

Les migrations sont ajoutées par motif de source. Un cache Python peut inclure le chemin absolu du profil de compilation. Le contrôle refuse tout paquet contenant un fichier .pyc. Le dossier de validation initial du 19 décembre en contient et doit rester local.

La construction limite temporairement PATH aux répertoires Python et Windows. Le contrôle lance le binaire avec seulement les chemins Windows. Le hook Qt conserve le moteur partagé utilisé par WebEngine et exclut le catalogue de démos et modules QML que l’application Widgets n’utilise pas. Tout binaire sans provenance identifiée dans les roues, la distribution Python ou la sortie PyInstaller est refusé.

Le workflow manuel **Check Windows folder build** reprend ces opérations et teste deux installations du même paquet dans un profil temporaire sans téléverser le résultat. Ne pas exécuter le workflow depuis une branche non relue.

## Notices locales

La construction ajoute NOTICES dans le dossier complet de l’application. Le contrôle utilise les tables de compilation et le même environnement Python pour comparer les fichiers à leurs originaux. Toute modification ou absence provoque un échec. Pour une construction déjà réalisée sans NOTICES, utiliser les deux commandes suivantes avec les chemins correspondant au même lot. La première refuse d’écraser un inventaire existant.

```powershell
.venv/Scripts/python installer/package_notices.py build/package/review6/AeroStudy dist/review6/AeroStudy
.venv/Scripts/python installer/package_notices.py build/package/review6/AeroStudy dist/review6/AeroStudy --verify
```

Le fichier `NOTICES/inventory.json` distingue les fichiers .dll, .pyd et .exe par leur chemin relatif, y compris les bibliothèques de même nom placées dans plusieurs dossiers. La section `native_sha256` répertorie leurs empreintes. La section `native_wheels` indique la distribution Python identifiée par le fichier RECORD. Les chemins sans correspondance figurent dans `native_outside_wheels`. Le contrôle compare chaque binaire à la source décrite dans COLLECT, puis à l’inventaire produit à la construction. Garder l’environnement et les entrées de compilation intacts jusqu’à cette vérification.

Le paquet utilise la saisie native Windows, le moteur multimédia Windows et la synthèse SAPI ou WinRT. La construction refuse les composants exclus par les filtres de collecte, notamment le clavier virtuel Qt, les profileurs QML et les DLL FFmpeg séparées. Voir le [registre des licences](../docs/THIRD_PARTY_LICENSES.md).

Les dossiers review1 à review4 ont été contrôlés avec des scripts antérieurs. Les inventaires et la sélection de composants diffèrent de review6. Conserver ces dossiers séparément et reconstruire sous un nouvel identifiant.

Le script check_windows.ps1 cherche aussi le chemin du profil de compilation dans les fichiers, les archives ZIP et les modules Python embarqués. Lancer ce contrôle sur la machine de construction avec le même compte. La recherche couvre les chaînes UTF-8 et UTF-16LE avec trois formes de séparateurs. Elle ne trouve pas tous les chemins possibles ni les informations présentes dans une image.

Ne pas distribuer les tables sous build, qui contiennent des chemins absolus. Examiner les éléments en attente dans [l’audit](../docs/RELEASE_AUDIT.md) avant diffusion.

## Tester avant distribution

1. Vérifier le résultat de check_windows.ps1 dans build/check-…/AeroStudy-check.txt. Le contrôle ouvre le binaire avec un profil temporaire. Il sélectionne « Plus tard » au premier lancement, parcourt les écrans et vérifie que Noor est désactivé. Il vérifie un caractère accentué par événement Qt, la détection d’un moteur vocal Windows et le démarrage du lecteur multimédia sans activer de périphérique. Il charge les tarifs et les migrations, crée une fiche sous le schéma 0012 dans une autre base temporaire, puis vérifie la fiche dans la base mise à jour et dans sa sauvegarde. Il contrôle aussi deux noms de fuseau lors du passage à l’heure d’été, une optimisation symbolique, une spline SciPy, un tracé avec exports PNG et CSV et une formule KaTeX dans la page Qt WebEngine. Ce parcours automatisé utilise une IA indisponible simulée.
2. Sur un compte Windows de test, copier le dossier entier et lancer AeroStudy.exe. Vérifier le premier démarrage, l’import d’un PDF fictif, les formules, les graphiques, les exports, les traductions et la fermeture.
3. Créer une fiche fictive dans l’ancienne version, quitter, puis ouvrir le même profil avec la nouvelle version. Vérifier la fiche et la sauvegarde précédant une éventuelle migration. Le test automatisé ne remplace pas un essai avec deux versions installées sur un compte Windows vierge.
4. Si un contrôle échoue, conserver le rapport en local. Ne pas publier de rapport brut contenant des chemins personnels. La procédure d’installation Python existante reste distincte.

Aucun téléchargement de modèle vocal, aucune clé et aucun envoi à un fournisseur payant ne sont nécessaires pour ce contrôle.
