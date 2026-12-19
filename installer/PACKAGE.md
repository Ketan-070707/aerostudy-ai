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

Le script refuse de remplacer un dossier dist/AeroStudy existant. Conserver la version précédente avant de relancer une construction. Le workflow manuel **Check Windows folder build** reprend ces opérations sans téléverser le résultat. Ne pas exécuter le workflow depuis une branche non relue.

## Tester avant distribution

1. Vérifier le résultat de check_windows.ps1 dans build/check-…/AeroStudy-check.txt. Le contrôle lance le binaire avec un profil temporaire, ouvre les écrans, vérifie les migrations, les tarifs embarqués et la désactivation de Noor. Il ne valide pas les fonctionnalités de chaque écran.
2. Sur un compte Windows de test, copier le dossier entier et lancer AeroStudy.exe. Vérifier le premier démarrage, l’import d’un PDF fictif, les formules, les graphiques, les exports, les traductions et la fermeture.
3. Créer une fiche fictive dans l’ancienne version, quitter, puis ouvrir le même profil avec la nouvelle version. Vérifier la fiche et la sauvegarde précédant une éventuelle migration. Le test automatisé de schéma complète cette manipulation.
4. Si un contrôle échoue, conserver le rapport en local. Ne pas publier de rapport brut contenant des chemins personnels. La procédure d’installation Python existante reste distincte.

Aucun téléchargement de modèle vocal, aucune clé et aucun envoi à un fournisseur payant ne sont nécessaires pour ce contrôle.
