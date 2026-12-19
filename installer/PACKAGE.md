# Paquet Windows de validation

La construction produit un dossier PyInstaller pour Windows x64. Distribuer un exécutable seul ne fonctionnerait pas. Les DLL de Qt, les données de l’application et les migrations doivent rester avec lui. La dictée et l’interruption par microphone sont réservées à l’environnement Python avec l’option voice. Les modèles Ollama, Tesseract et les données de l’utilisateur ne font pas partie du paquet.

## Construire

Dans un checkout dédié, depuis la racine du dépôt sous PowerShell avec Python 3.13 et uv, exécuter chaque commande après réussite de la précédente.

```powershell
uv sync --locked
uv pip install --only-binary :all: pyinstaller==6.22.3
.\installer\build_windows.ps1
.\installer\check_windows.ps1
```

Le script refuse de remplacer un dossier dist/AeroStudy existant. Pour comparer deux versions, passer le même paramètre, par exemple `-BuildId review3`, à la construction et au contrôle. Le nouveau dossier est alors dist/review3/AeroStudy. Garder les sorties de construction sous build/package pour examiner les dépendances embarquées.

Les migrations sont ajoutées par motif de source. Un cache Python peut inclure le chemin absolu du profil de compilation. Le contrôle refuse tout paquet contenant un fichier .pyc. Le dossier de validation initial du 19 décembre en contient et doit rester local.

Le workflow manuel **Check Windows folder build** reprend ces opérations sans téléverser le résultat. Ne pas exécuter le workflow depuis une branche non relue.

## Notices locales

La construction ajoute NOTICES dans le dossier complet de l’application. Le contrôle utilise les tables de compilation et le même environnement Python pour comparer les fichiers à leurs originaux. Toute modification ou absence provoque un échec. Pour une construction déjà réalisée sans NOTICES, utiliser les deux commandes suivantes avec les chemins correspondant au même lot. La première refuse d’écraser un inventaire existant.

```powershell
.venv/Scripts/python installer/package_notices.py build/package/review3/AeroStudy dist/review3/AeroStudy
.venv/Scripts/python installer/package_notices.py build/package/review3/AeroStudy dist/review3/AeroStudy --verify
```

Le fichier `NOTICES/inventory.json` distingue les fichiers .dll, .pyd et .exe par leur chemin relatif, y compris les bibliothèques de même nom placées dans plusieurs dossiers. La section `native_sha256` répertorie leurs empreintes. La section `native_wheels` indique la distribution Python identifiée par le fichier RECORD. Les chemins sans correspondance figurent dans `native_outside_wheels`. Le contrôle compare chaque binaire à la source décrite dans COLLECT, puis à l’inventaire produit à la construction. Garder l’environnement et les entrées de compilation intacts jusqu’à cette vérification.

Les anciens dossiers review1 et review2 ont été contrôlés avec la version antérieure du script. Leur inventaire est incomplet pour ce contrôle. Conserver ces dossiers séparément et reconstruire sous un nouvel identifiant.

Ne pas distribuer les tables sous build, qui contiennent des chemins absolus. Examiner les éléments en attente dans [l’audit](../docs/RELEASE_AUDIT.md) avant diffusion.

## Tester avant distribution

1. Vérifier le résultat de check_windows.ps1 dans build/check-…/AeroStudy-check.txt. Le contrôle ouvre le binaire avec un profil temporaire. Il sélectionne « Plus tard » au premier lancement, parcourt les écrans et vérifie que Noor est désactivé. Il charge les tarifs et les migrations, crée une fiche sous le schéma 0012 dans une autre base temporaire, puis vérifie la fiche dans la base mise à jour et dans sa sauvegarde. Il contrôle aussi deux noms de fuseau lors du passage à l’heure d’été, une optimisation symbolique, une spline SciPy, un tracé avec exports PNG et CSV et une formule KaTeX dans la page Qt WebEngine. Ce parcours automatisé utilise une IA indisponible simulée.
2. Sur un compte Windows de test, copier le dossier entier et lancer AeroStudy.exe. Vérifier le premier démarrage, l’import d’un PDF fictif, les formules, les graphiques, les exports, les traductions et la fermeture.
3. Créer une fiche fictive dans l’ancienne version, quitter, puis ouvrir le même profil avec la nouvelle version. Vérifier la fiche et la sauvegarde précédant une éventuelle migration. Le test automatisé ne remplace pas un essai avec deux versions installées sur un compte Windows vierge.
4. Si un contrôle échoue, conserver le rapport en local. Ne pas publier de rapport brut contenant des chemins personnels. La procédure d’installation Python existante reste distincte.

Aucun téléchargement de modèle vocal, aucune clé et aucun envoi à un fournisseur payant ne sont nécessaires pour ce contrôle.
