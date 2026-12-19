# Première séance de révision

## Installer et vérifier

Sur Windows 10 ou 11, installe Python 3.13 avec le lanceur py. Lance `Installer_AeroStudy.bat` depuis un dossier décompressé. L’application s’ouvre à la fin de l’installation. Utilise `Demarrer_AeroStudy.bat` pour les lancements suivants. Choisis la langue et le thème. Si Ollama est absent, commence par la bibliothèque, les fiches et les laboratoires. Le diagnostic dans Paramètres indique les services détectés. La procédure développeur avec dictée se trouve dans le [README](../README.fr.md).

## Passer du cours à une question

1. Dans Bibliothèque, importe le [PDF d’essai](../tests/fixtures/corpus/cm_mecanique_solide.pdf). Attends la fin de l’import et recherche « moment ». Vérifie le passage dans son contexte. Pour des scans, installe Tesseract avec le français et vérifie le texte reconnu.
2. Ouvre Fiches, choisis ce document et génère une synthèse. Compare les références avec le PDF et corrige le Markdown. Enregistre puis exporte en Markdown, PDF ou Word. La carte mentale reprend la structure des titres. Dans [la démonstration](screenshots/revision.gif), les six pages du cours sont citées et les titres sont raccourcis dans l’éditeur. La synthèse et le tableau ignorent les dernières lignes numérotées reconnues sur au moins deux pages distinctes. Une mention isolée ou atypique peut rester. Les sélections et le mode détaillé conservent les lignes d’origine.
3. Dans Exercices, choisis le moment d’une force. Indique la valeur et l’unité demandée. Relis le corrigé et reproduis le calcul dans le laboratoire. Les résultats scientifiques servent à apprendre. Ne les utilise pas pour dimensionner un appareil ou préparer un vol.
4. Dans **Partiels → Annales → Sujet libre**, conserve la question de mécanique proposée. Clique sur **Commencer**, réponds, puis sélectionne **Rendre la copie** et confirme. Compare tes réponses ouvertes au corrigé et attribue les points. Dans **Correction → Khôlle orale**, reprends les questions une par une au clavier ou à la voix. Relis la transcription avant de valider, notamment les signes et les unités.
5. Ajoute une séance au planning et lance le minuteur. Marque la séance terminée après le travail. Les rappels nécessitent une application ouverte. Le temps déclaré et la maîtrise par chapitre ne prédisent pas ta note.

## Choisir ce qui quitte le PC

Pour les réponses locales, configure un modèle installé dans Paramètres → IA locale. Dans Assistant, l’envoi normal reste local. Une demande payante exige une clé, des plafonds suffisants et un accord pour le contenu affiché. Refuse si un extrait ou l’historique ne doit pas être partagé. Le coût affiché est une estimation.

La dictée requiert une activation explicite. Pendant l’écoute, Ctrl+Alt+M coupe le micro. Pour lire une fiche sans écoute, choisis Lire à voix haute. Pour interrompre la synthèse en parlant, utilise un casque et choisis Lecture avec micro. L’[interface Noor](integrations/noor.md) est facultative.

## Protéger ses données

Dans Paramètres, crée une sauvegarde de la base avant toute mise à jour. Pour conserver aussi les fichiers importés, exporte tes données et conserve l’archive dans un emplacement privé. Ne joins pas une archive à une issue. Les clés Windows sont à oublier séparément. Pour réinstaller depuis les sources, ferme AeroStudy et relance l’installateur. Si la migration échoue, conserve les copies antérieures et le diagnostic local.
